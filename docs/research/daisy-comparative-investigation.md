# Daisy comparative architectural investigation (COMP.1)

## 1. Executive summary

**Daisy strengthens the feasibility case for ahead-of-time Windows-to-macOS
translation and exposes useful opportunities for Forge. It does not establish
that either project's architecture is generally faster or more correct.**
Daisy has substantially broader implemented application infrastructure. Forge's
current advantage is a narrower, explicit execution contract and more structured
qualification of that contract; comprehensive Windows compatibility remains a
goal. Neither breadth nor strict admission alone establishes end-to-end fidelity.
[D-readme] [D-release] [F-readme] [F-testing]

The most consequential findings are:

1. **Retain the guest-memory architecture.** Daisy contains concrete
   approximations of reservation, commitment and protection, including widened
   host-page protection on its 64-bit path. The reviewed source does not supply
   independent 4 KiB guest-page enforcement for those accesses. These are reasons
   to preserve Forge's logical guest state, allocation/backing/view distinction
   and checked access boundaries. They do not make identity or base-plus-offset
   mapping intrinsically incorrect. [D-vm64] [D-vm32] [F-memory]
2. **Learn from block-oriented recovery without changing output language.**
   Daisy's ARM64 backend generates C for guest basic blocks, uses an explicit
   register context and preserves guest code addresses for dispatch. This reduces
   dependence on complete function recovery. Forge should qualify additional
   evidence-based recovery cases; a rewrite from LLVM IR to C has no measured
   justification. [D-lift] [D-arm64] [F-program]
3. **Keep unsupported behavior explicit.** Daisy's 64-bit missing-import path
   normally logs once and returns zero, with selected special return values and a
   strict diagnostic option. Zero can be success for some APIs. Forge should
   retain publication gates and typed unsupported outcomes; compatibility progress
   must not turn an unimplemented effect into an apparent successful operation.
   [D-loader64] [F-provider]
4. **Continue the qualified hybrid runtime strategy.** Daisy demonstrates
   implemented composition of translated modules and native services. Its loading
   breadth is ahead of Forge, but unload, callback, TLS and state ownership need
   separate qualification. Forge's next useful provider result remains the bounded
   additional-image contract, whose reference fixture is already qualified.
   [D-loader64] [F-provider] [F-provider-pair]
5. **Separate CPU AOT from resource policy.** Daisy's current shader paths include
   runtime conversion and compilation. Its old all-AOT design note is not a
   current implementation specification. A native main executable also does not
   establish that every packaged helper is native ARM64. Forge should define
   these policies per subsystem before graphics work. [D-map] [D-package]
   [D-d3d11] [D-d3d12]
6. **Adopt useful verification ideas, preserve their limits.** Daisy has
   instruction-state differential testing and negative controls, not merely
   screenshots. Its reported ARM64 certification uses Rosetta as the x86
   reference and covers selected instruction forms and states. Public game
   reports contain meaningful gameplay, but do not establish sustained native
   ARM64 or comprehensive scenario qualification. [D-certify] [D-arm64]
   [D-game11] [D-game12]
7. **Measure before claiming an optimization advantage.** Published small-kernel
   results include both favorable and unfavorable ARM64 outcomes; callback-heavy
   work is particularly relevant. There is no equivalent-workload Forge/Daisy
   comparison in this investigation. Compiler memory, recovery coverage and
   cache behavior deserve measurements alongside runtime speed. [D-speed]
   [D-arm64] [D-build32] [D-build64]
8. **Qualify guest CPU advertisement before optional ISA dispatch.** Daisy's
   pinned corrective commit reports an AVX-selected CRT path reaching an
   unlifted SSE4.2 string comparison. Forge currently rejects CPU-query
   instructions and has no implemented processor-feature service. A future
   capability contract must align advertised semantics, instruction admission,
   state and module policy. This is a preventive requirement, not an established
   present Forge feature-reporting defect. [D-revision] [D-cpu-qualification]
   [F-cpu-negative] [F-service-catalogue]

**Recommended sequence:** continue MEM.2a → MEM.2b → MEM.3 → MEM.4, respect the
existing EXEC/CONC prerequisites, and progress RTP through its bounded
multi-image slice. Fold the concrete page, failure and lifecycle scenarios below
into those milestones. The additional near-term research worth scheduling is a
small recovery experiment and an I/O ownership investigation, not a drive for
graphics feature parity. All new dispositions and tasks in this report are
**recommendations**, not amendments to accepted contracts. [F-memory]
[F-exec] [F-conc] [F-provider]

COMP.1a adds the bounded **CPU.1** proposal, triggered before optional instruction
capabilities affect guest runtime dispatch. It does not reorder or
unconditionally block unrelated MEM, RTP, EXEC, CONC or I/O work. The
certification evidence now accounts for both historical author reports:
2,063 forms / 33,008 state comparisons and 3,283 forms / 52,528 comparisons.
Neither total establishes complete ISA or application correctness.
[D-arm64-original] [D-avx-commit]

## 2. Research baseline and methodology

| Item | Recorded baseline |
| --- | --- |
| Research date | December 7, 2026, America/New_York |
| Forge | `9f19919e39b1c236339aaa8182a42477f34cd2a6`, latest `main` resolved at the start; MEM.2a.2 (#58) |
| COMP.1a continuation | PR #60 head `3f34de1c5f5ccb95122d5287f9825a8fcfa6b9e2`; its compiler, runtime and existing architecture contracts are unchanged from the Forge baseline above |
| Daisy | `886245e9339aed815387677f688b4e1a5dc1ec1a`, latest `main` resolved at the start |
| Daisy published release | v1.2; published December 3, 2026 at 04:12:08 UTC, December 2 at 23:12:08 EST; its tag resolves to the same Daisy commit |
| Research host | Linux 6.18.64, x86_64, glibc 2.41; Python 3.12.16; Git 2.56.1 |
| Available execution environment | Source inspection only; no macOS ARM64 host, Apple SDK, `xcrun`, LLVM, CMake or native Windows reference available in this workspace |
| Forge documented target/toolchain | Windows AMD64 PE32+ → macOS ARM64; stable LLVM 23.x, with quality/fixture workflows pinned to 23.1.5 and Python 3.12 |
| Daisy documented target/toolchain | Windows x86/x64 and legacy x86 Mac inputs; x86_64/ARM64 Mac output; macOS 13+, Apple's command-line tools, Python 3.12+ and Capstone; external packaging inputs listed in its README |
| Actual experiments in COMP.1 | Repository/source identity checks and documentation validation only; no translation, native execution, timing, application or game run |

Sources: [Forge commit][F-revision], [Daisy commit][D-revision],
[release/tag][D-release], [Forge build][F-build], [Daisy README][D-readme].
The source inventory in
[`daisy-comparative-investigation-sources.json`](daisy-comparative-investigation-sources.json)
records file identities and the mutable issue/release metadata examined. It
contains no Daisy implementation or test material.

COMP.1a retains both original research baselines. Its additional Forge source
audit is pinned to the reviewed PR head; historical Daisy records are explicitly
attached to their own commits. Neither inspection of earlier commits nor newer
platform documentation advances the Daisy release baseline. [F-comp1-head]
[D-arm64-original] [D-avx-commit]

### Evidence rules

| Label | Meaning |
| --- | --- |
| **Source-observed** | A path or condition exists in the pinned implementation. This establishes what the source expresses, not that this investigation ran it. |
| **Author-reported** | A maintainer's documented result or a contributor's test report. Version, architecture and workload limits remain attached. |
| **User-reported** | An issue author's observation; not independently reproduced here and not automatically attributable to a particular root cause. |
| **Documented contract** | A platform or compiler specification; distinct from either project's conformance to it. |
| **Derived** | An inference from identified evidence; assumptions and remaining tests are stated. |
| **Proposed** | A recommendation or unrun experiment. |

No Daisy runtime behavior is labeled **independently verified by COMP.1**.
Existing Forge receipts remain evidence of their recorded capture revisions;
reading them is neither a new run nor a current requalification. Apply the
repository's existing [historical-integrity/applicability distinction][F-evidence]
to future executions. No second qualification mechanism is introduced.

The review covered source, tests, build orchestration, the three published Daisy
release descriptions, and the public issue/PR collection returned on the research
date. Issue and PR text is a dated external observation, not immutable source.
An open PR's demonstration is not evidence that its changes are in the pinned
release. No linked game binary, uploaded patch, release executable or proprietary
application was downloaded or run.

### Reconciling changing documentation

Daisy's `DAISY.md` is dated November 24 and describes an earlier Intel-oriented
pipeline and a policy against runtime shader conversion. `docs/ARM64.md` records
windowed examples as built but not run, with real games and large 64-bit programs
still untested. Its Intel-default statement also needs an entry-point qualifier:
the low-level 32-bit build CLI still defaults to x86_64, while
`app/convert.sh` selects ARM64 on Apple Silicon and packages runtime shader
helpers. v1.2 advertises the newer application path. Use source to determine
current routing, old documents for their recorded observations, and the release
for current author claims. The evidence does not tell us when each larger
application was qualified on ARM64. [D-map] [D-arm64] [D-build32] [D-package]
[D-release]

Forge also has historical status tables. RTP.3's older MEM summary does not
override the newer memory document: **MEM.2a.1 allocation ownership and
MEM.2a.2 backing/view ownership have landed** at this baseline; general page-state
ownership and commit accounting remain subsequent work. RTP.4a.0 qualifies the
reference fixture, not Forge's multi-image execution. [F-memory] [F-provider-pair]

## 3. Licensing and provenance assessment

Forge-authored material is Apache-2.0 WITH LLVM-exception. Daisy's root license is
PolyForm Noncommercial 1.0.0, with a NullMoth Systems notice. Those are materially
different reuse and distribution terms. In particular, PolyForm's personal
research category includes a condition concerning anticipated commercial
application; public source availability is not a general commercial-use grant.
This is an engineering provenance assessment, not a legal determination for a
future use or distribution. [F-license] [F-licensing] [D-license] [P-polyform]

This investigation kept the Daisy checkout outside Forge and produced original
analysis, source links, identities and independently formulated scenarios.
It introduces no Daisy source, translated source, generated output, fixture,
test, dependency, binary, copied patch or proprietary application into Forge.
Source inspection was authorized for comparative research; it was not a
clean-room implementation exercise.

For any subsequent implementation:

- Start from the required Windows/ISA behavior, Forge's contracts, independently
  authored tests and separately qualified permissive upstreams.
- Do not use a Daisy function, generated table, test vector collection or patch
  as an implementation specification to reproduce mechanically.
- Preserve the research provenance and identify source-exposed reviewers. Where
  implementation independence is consequential, separate the researcher from
  implementers and provide a behavior-only brief grounded in primary contracts.
  Source inspection alone is not evidence that Forge's license has changed.
- Obtain a suitable rights basis before any Daisy execution for a commercially
  directed investigation or reuse. No such execution or reuse is necessary for
  this report's conclusions.

Daisy's product also has dependencies with their own provenance obligations.
Its README requires externally supplied Python/Capstone/7-Zip, shader tools,
Microsoft redistributable DLLs and Apple's Metal converter. The conversion script
can package a Wine-project shader compiler and its license, and generates Steam
interface tables from an external download. The root license alone does not
resolve every resulting application's distribution rights. Forge's permissive
license similarly grants no rights to the input Windows program, proprietary
DLLs or a future third-party shader stack. Qualify the actual artifact and its
notices when those inputs become a consumer requirement. [D-readme] [D-package]
[F-licensing]

## 4. Comparative architecture analysis

### 4.1 Compiler and translation

| Boundary | Daisy ARM64 path | Forge |
| --- | --- | --- |
| Decode/recover | Capstone; recursive discovery plus metadata, pointer and pattern candidates | LLVM MC; recovered function group with owned CFG/call evidence |
| Semantic representation | Explicit guest CPU context and generated block C functions | Explicit guest context, register/flag/address proofs and LLVM IR |
| Native compilation | Clang optimization of generated C; separate translation units | LLVM optimization/object emission over admitted IR |
| Guest control flow | Direct tail transfers or guest-address dispatcher; guest calls/returns manipulate guest stack | LLVM blocks inside functions; native calls for ordinary guest calls; qualified tail transfers |
| Bridge | Generated guest ABI invokers and native/guest callback adapters | Typed service catalogue and bounded proved callback dispatch |
| Publication meaning | Can retain runtime stops for unlifted instructions or unknown targets | Rejects unsupported reachable forms in its admitted recovery path |

Sources: [D-lift] [D-build32] [D-build64] [D-cpu32] [D-cpu64] [F-program]
[F-native-output] [F-lifting]. Daisy's x86_64 output uses a different rewriting
path; its observations cannot automatically qualify ARM64 lifting.

Daisy's block functions use guaranteed tail calls. Guest recursion therefore
does not consume a new host call frame for every guest call. Blocks keep active
registers and lazy flags in locals, materialize context at transfers, and can
retain a self-loop locally. Output is sharded at 4,000 blocks to bound individual
compilation units. It is inaccurate to model every guest instruction as a
dispatcher call. The x86 guest dispatcher uses a hash table; the x64 path has a
per-thread 4,096-entry cache followed by module lookup and binary search.
[D-lift-blocks] [D-cpu32] [D-cpu64] [P-musttail]

Forge already has a shared guest register context, a distinct modeled guest stack
and qualified `musttail` transfers. The difference is where native call
boundaries occur, when state must be materialized and what evidence is required
for a destination. A function-oriented lowering can still acquire dispatch or
continuation adapters later; no fundamental impossibility of fibers or nonlocal
execution follows solely from emitting functions. [F-program] [F-exec]

**Derived tradeoff:** larger Forge CFGs can expose cross-block optimization
without repeated context serialization; separate Daisy block units can limit
that optimization while bounding compilation cost and tolerating less complete
function structure. Neither conclusion is a speed measurement. Both C and LLVM
IR require care with integer widths, overflow, aliasing, faulting effects and
floating-point behavior. Direct IR offers explicit control, while C integrates
with a mature frontend; neither automatically preserves machine semantics.

#### Recovery, original addresses and unsupported code

Daisy uses unwind ranges, entries/exports, relocation and address-taking
candidates, exception continuations, switch recognition and prologue heuristics.
Its broader recovery is a useful coverage lead, but guessed starts/table extents
are not proofs. Forge should compare independently authored incomplete-metadata
and decoy-data fixtures before admitting a new rule. Keep discovery, validation
and execution admission distinct. [D-discovery] [D-rewrite] [F-program]

Original code addresses remain guest values relative to the selected image base,
not native block pointers. A module may first be rebased. The reviewed no-
relocation x64 path can adjust aligned data words whose numeric values fall in
the old image range, with exclusions for certain metadata and string tails.
**Derived risk:** an integer constant can satisfy that predicate without being
a relocatable pointer. An independent fixture should contain both a real pointer
and an equal-valued integer, and establish when rebasing must be refused.
This report did not execute that scenario. [D-rebase]

Unlifted instructions and unresolved dispatch targets can become runtime stops
even after successful conversion. That improves exploratory reach but permits a
failure to remain latent until a later branch. Forge's narrower admission also
does not prove that every path in the original binary was discovered; its claim
must remain the documented supported subset. [D-unlifted] [D-cpu32] [D-cpu64]
[F-lifting]

General dynamically generated CPU code is not established. Daisy recognizes some
constructed thunk patterns and describes LuaJIT interpreter use; its README
excludes general .NET/Mono code generation. Reading original bytes, patching
data in an executable section, modifying a subsequently executed instruction and
creating entirely new code are four different contracts. Require separate
supported/rejected outcomes for them. AOT shader policy does not decide any of
these CPU-code contracts. [D-cpu32] [D-cpu64] [D-readme]

### 4.2 Guest memory

For x86 guests on ARM64, Daisy establishes a 4 GiB window and converts a guest
address by adding its zero-extended value to a native base. Runtime-image aliases
make selected native data representable in that window. The first 64 KiB is
protected. Reverse conversion can log and truncate an out-of-window pointer,
so representability must still be qualified at every escaping-pointer boundary.
This is neither x86 identity mapping nor a security sandbox. [D-window]
[D-pointer]

For x64 ARM64, image mapping requests the selected guest base as a host address
and checks that it was obtained. Heap services expose host allocations and
access helpers use host-address-compatible values. This simplifies bridging but
couples placement and visible allocation behavior to the host. A failed
fixed-address mapping is an explicit restriction, not evidence that this policy
cannot work for any useful application. [D-map64] [D-heap64]

Forge's separate guest address, allocation, backing and view identities allow
more policy freedom. At this pin, the allocation/backing/view owner exists;
general guest page-state transitions, commit accounting and unified access
semantics are still being implemented. Existing backing remains C++ storage or
linked constants. Compare Daisy's implementation with that landed subset and
the separately labeled accepted target. [F-memory]

| Operation | Daisy source-observed behavior | Qualification implication |
| --- | --- | --- |
| x86 reserve/commit | Low-heap allocation is accessible; commit inside a recorded reservation returns a pointer | Distinct inaccessible reserved state is not established |
| x86 ordinary protection | Reports old RW and succeeds without changing protection; rewritten-text handling is separate | API success does not prove that a forbidden access faults |
| x86 decommit/query | Decommit remaps RW; query generally synthesizes committed/RW information with special cases | Query/state semantics need independent oracles |
| x64 protection | Rounds to host pages and retains RW when only part of a host page is covered | Protecting a guest subpage need not enforce the requested restriction |
| x64 decommit | Remaps only completely covered host pages | Preserving neighboring bytes alone does not make the decommitted subpage inaccessible |
| x64 query | Derives results from Mach mapping/protection information | Host mappings alone do not encode all guest state/modifiers |
| x64 file views | Uses shared/private host mapping and 64 KiB offset checks; explicit view placement is limited | Shared backing exists, but full Windows view/lifetime semantics remain partial |

Sources: [D-vm32] [D-vm64] [D-heap64] [D-files64].
Windows distinguishes inaccessible reserved/decommitted state from committed
pages and applies protection to the guest pages intersecting a range.
Those contracts support identifying the source-level approximations; native
execution is still required for a receipt of the actual fault/result.
[P-pages] [P-protect] [P-free]

The low-heap allocator's 4 KiB unit/remapping combination has additional
external evidence: open PR #35 reports neighboring live-byte corruption on a
16 KiB-page M2 at the exact pinned Daisy revision, encountered around game
save/load or exit. The implicated mechanism is present in source; the
submitter's native reproduction and proposed repair are **not independently
verified here and not merged into this pin**. No test or patch was imported.
[D-lowheap] [D-page-issue]

**Architectural implication:** a flat window or identity fast path can coexist
with authoritative logical guest state. The findings justify that state and its
access checks, not a ban on efficient addressing. Retain Forge's MEM design.
Future fast paths must prove the same permissions, alias identity, lifetime and
fault contract; host protection can be an optimization where granularity agrees.

#### Stacks, aliases and concurrent mutation

Daisy x64 allocates accessible guest stacks and publishes bounds in the TEB;
fibers have separately allocated storage. These paths do not establish Windows
reserve/commit/guard-growth equivalence. Runtime aliases and file views also
need explicit byte-sharing and release tests. A pointer still fitting the guest
address width says nothing about whether its allocation remains alive.
[D-cpu64] [D-fiber64] [D-window] [D-files64]

Table mutexes do not, by themselves, coordinate all direct generated accesses
with protection, release or reuse. The reviewed paths do not demonstrate a
common access-authority/mutation protocol. This is a named concurrency
qualification gap, not an executed race finding. Forge's distinct obligations
for borrow scope, backing lifetime and mutation completion remain appropriate;
the current managed restriction must remain visible. [F-conc] [F-memory]

### 4.3 Execution and concurrency

Daisy has real thread creation, guest TEB/TLS setup, per-thread CPU state,
nested guest entry, callback marshalling and x64 fibers. The x64 typed callback
path handles selected integer/FP argument mappings; an older ARM64 note's blanket
FP-callback limitation is not the current source boundary. Its exact stack,
aggregate and fallback cases still require qualification. [D-cpu64]
[D-callback-test] [D-thread64]

The x64 exception path builds a Windows-shaped context from guest state,
tracks nested native entry levels, supports jump-buffer state and can resume
guest dispatch. The lifter synchronizes dirty state before selected faulting
accesses. This is substantive implementation beyond a crash logger. It does
not establish all fault context, REP partial progress, FP/vector environment,
or cleanup of native frames abandoned by an exceptional transfer. The x86
ARM64 crash path terminates and has weaker state attribution; issue #37 reports
a deliberate handled-SEH probe becoming fatal in v1.2. Keep these widths
separate. [D-cpu64] [D-seh64] [D-sync-state] [D-crash32] [D-seh-issue]

| Concern | Observed evidence | Required independent scenario |
| --- | --- | --- |
| Ordinary shared accesses | Daisy's ARM64 note explicitly leaves x86 ordering assumptions exposed | Publication/polling litmus with allowed outcomes and progress; inspect generated access semantics |
| Locked operations | Aligned compiler atomics coexist with a shared spinlock-backed misaligned path | Overlapping widths/aliases and aligned-versus-fallback accesses must share an indivisibility protocol |
| Thread suspension/context | x64 Mach suspension exists; ARM64 Get/SetThreadContext are unsupported; x86 remote suspension is limited | Suspend at a defined boundary, observe/resume the declared guest state |
| Fiber-local storage | x64 FLS array is host-thread-local; the inspected fiber switch does not switch that array | Two fibers, same index, different values and exact cleanup-callback counts |
| TLS/retirement | x64 thread blocks are intentionally retained and the pthread key lacks a destructor | Repeated create/exit and module attach/detach with bounded live resources |
| Nested callbacks/nonlocal exit | Guest state and reentry mechanisms exist | Preserve/abandon the right frames, locks, borrows, register state and cleanup obligations |

Sources: [D-arm64] [D-atomic] [D-thread64] [D-fls64] [D-fiber64]
[D-loader-tls] [D-cpu64]. Windows defines FLS in relation to the current fiber;
an event or thread-local slot is not interchangeable with that contract.
[P-fibers] [P-fls]

**Derived:** sequentially consistent locked operations cannot alone restore
the complete x86 model for ordinary accesses, and a slow-path lock does not
coordinate with accesses that never acquire it. LLVM's treatment of atomics,
ordinary races and optimizer transformations reinforces the need to define
access populations explicitly. These are the issues CONC already identifies;
the report supplies no reason to remove Forge's managed restriction. [P-llvm]
[F-conc]

Forge currently has bounded callbacks and tagged terminal results, not general
guest threading, fibers, Windows dispatch or editable asynchronous CPU
continuations. Retain the current native-call design and EXEC contracts until
a real resumption consumer justifies a prototype against a dispatcher model.
The comparison supplies a candidate experiment, not an accepted redesign.
[F-exec] [F-fault] [F-runtime]

### 4.4 Windows runtime and platform services

Daisy preconverts a module universe and later loads/binds within it. The x64
loader handles exports, forwarded exports, imports, delayed-import tables,
TLS callbacks and process attach, with deferred optional modules. Delayed imports
are bound when that image loads; this is not arbitrary runtime translation of a
previously unknown DLL. The loader can use translated exports or native
compatibility implementations. [D-loader-bind]

Its x86 loader combines native C-runtime entries with selected translated
runtime exports, including missing C++/exception/RTTI functions, and has special
pairing rules for nonlocal-transfer functions. Supplied runtime modules are not
necessarily preserved intact as the sole implementation. The x64 path aliases
several API-set/UCRT requirements to native handlers. This supports Forge's
hybrid direction, but shared names and signatures do not prove matching errno,
FP effects, allocator ownership, FILE representations or termination behavior
across CRT families. Forge's RTP.2a/RTP.2b findings already demonstrate why the
coherent state domain, not the function spelling, determines a safe substitution
boundary. [D-crt32] [D-loader32] [D-crt64] [D-loader-alias] [F-provider]

The x64 missing-import fallback normally returns zero, with selected
HRESULT/GDI+ exceptions and optional strict termination. Some omitted modules
can also be represented by stand-ins. That can expose more of an application
for exploration, but cannot qualify the requested operation. x64 FreeLibrary
returns success without unload; x86 has a separate reference-count/detach path.
Do not transfer a lifecycle claim from one runtime to the other.
[D-loader64] [D-loader-alias] [D-unload64] [D-unload32]

| Platform area | Implemented Daisy path | Limit and Forge lesson |
| --- | --- | --- |
| Handles/synchronization | Typed x86 handles; x64 native objects/encoded descriptors; events, mutexes and semaphores | Qualify reuse, close while waiting, ownership, abandonment and naming |
| Filesystem | Path translation and descriptor I/O; x86 overlapped result fields/events and alertable callback queue | Synchronous completion is allowed in some asynchronous APIs; verify exact position, share/delete, naming and error contracts |
| Pending I/O/cancellation | x64 pipe workers retain operation state and guest buffer/OVERLAPPED pointers | Qualify completion-versus-cancel, retirement and handle reuse per operation |
| Completion ports | x64 creation/posting use an event placeholder, without preserving supplied completion tuples | Not full Windows completion-port semantics; use two distinct packets as a minimal oracle |
| Networking | POSIX socket adaptation, Windows error mapping and event/message notifications | Does not establish overlapped socket/IOCP, option or address-family completeness |
| Registry | Limited persisted x86 model; narrower selected x64 values | Report guest width and supported keys/operations |
| COM | Selected class/interface factories and native object adapters | Not evidence for general apartments, marshaling, activation and object lifetime |
| Process management | Inspected CreateProcess paths return failure | General child Windows processes remain outside demonstrated support |

Sources: [D-vm32] [D-files32] [D-files64] [D-pipes64] [D-iocp64]
[D-net64] [D-net32] [D-reg32] [D-reg64] [D-com64] [D-com32]
[D-process32] [D-process64]. Windows completion packets carry bytes, key and
OVERLAPPED identity; merely signaling an event does not preserve those values.
[P-iocp]

For Forge, these are future consumers of the current memory/execution
contracts. The useful first research boundary is I/O operation/handle/buffer
ownership, followed by a small deterministic filesystem slice. Network adapters,
registry and COM need their own contracts later. No production I/O framework
or replacement runtime is introduced by COMP.1.

### 4.5 Graphics, audio and application integration

| Subsystem | Daisy architecture and evidence | Foundational dependency / limitation |
| --- | --- | --- |
| Direct3D 9 | Metal renderer, fixed-function and shader paths; some 32/64-bit rendering mechanics are shared through layout adapters | Guest resource layouts, lock/unlock lifetime, render-state and pixel oracles |
| Direct3D 11 | Metal objects/state translation; on-demand DXBC-to-Metal helper and D3DCompile/HLSL helper paths | Shader/resource discovery, subprocess failure, cache correctness and readback |
| Direct3D 12 | Metal-facing command/object layer and runtime converter/cache for first-use shaders | Queue/fence/resource lifetime and explicitly supported shader stages |
| DirectDraw | Software surfaces, palettes, blits and flips with guest-visible locked pixels | Pitch/layout, pointer conversion, window identity and UI-thread ownership |
| OpenGL | WGL adapters over macOS CGL/OpenGL and native presentation | Supported host profile and adapter behavior; this is not an OpenGL-to-Metal recompiler |
| Audio/input | Core Audio/AudioQueue, native input/window mechanisms and guest callbacks | Callback thread attachment, reentry, buffer retirement and shutdown |
| Steam | Guest-shaped objects/adapters over installed Steam for Mac; generated interface tables | ABI/layout/version identity, callbacks and ownership; no DRM bypass |
| App/plugin packaging | Conversion/build/sign/install path, writable data outside the bundle; plugins have separate defaults | Complete dependency/architecture inventory, rebuild safety and user-data preservation |

Sources: [D-d3d9] [D-d3d11] [D-d3d12] [D-ddraw] [D-gl] [D-wgl]
[D-audio] [D-audio32] [D-steam] [D-steam-build] [D-package].
These are real implementation paths, not assertions of complete API-family
conformance. Historical focused rendering/readback tests are stronger evidence
than the presence of an export name, but still cover their named samples.
[D-map]

Daisy currently handles resources not fully known at conversion time by
recording shaders, invoking converters, compiling through Metal APIs and caching
results. D3D9/11/12 paths differ. Its November all-AOT policy cannot describe
these current paths. A meaningful Forge policy can retain **CPU AOT** while
separately admitting runtime shader conversion, or offer a prepopulated-cache
profile with explicit failure on missing resources. That choice needs later
qualification; it does not imply admission of general CPU JIT.
[D-package] [D-d3d9] [D-d3d11] [D-d3d12]

One concrete packaging detail matters: when the D3D11 packaging condition
matches, the script copies the x86_64 Python distribution even though the main
application may be ARM64. The runtime can launch the corresponding helper.
This is a source-observed architecture dependency, **not an observed Rosetta
invocation in COMP.1**. Inventory the entire bundle and spawned process graph
before describing an application as entirely native. [D-package] [D-d3d11]

### 4.6 Guest-visible CPU capabilities (COMP.1a)

#### The reported failure and the corrective boundary

**Author-reported:** commit `886245e` describes SQLite's `strrchr` reaching an
unlifted legacy `PCMPISTRI` after Microsoft's CRT selected a path in response to
AVX advertisement. It also reports a secondary failure in the unsupported-
instruction diagnostic path that left the program hanging. The commit changes
both feature qualification and stop reporting. No SQLite executable, CRT
version, input hash or independently reproduced run accompanies this
investigation; the workload diagnosis remains the author's report.
[D-revision]

**Source-observed:** the lifter's image-level veto now includes unlifted legacy
`PCMPESTRI`, `PCMPESTRM`, `PCMPISTRI` and `PCMPISTRM`. The x64 runtime aggregates
the veto across registered `app_a64` images. When any such image vetoes the
optional group, it suppresses FMA, XSAVE, OSXSAVE and AVX in leaf 1 and
BMI1/AVX2/BMI2 in leaf 7. SSE4.2 remains unadvertised. This is a concrete
dispatch mitigation tied to recovered module contents; it is not a complete
CPU-model qualification. [D-cpu-qualification] [D-cpu-veto] [D-cpuid]

The relevant source mapping is explicit; the grouping is Daisy's policy rather
than a claim that BMI or every grouped feature architecturally depends on AVX:

| Query | Fields involved in the reviewed policy |
| --- | --- |
| `CPUID(1).ECX` | FMA bit 12; SSE4.2 bit 20 (always clear); XSAVE bit 26; OSXSAVE bit 27; AVX bit 28 |
| `CPUID(7, 0).EBX` | BMI1 bit 3; AVX2 bit 5; BMI2 bit 8 |
| `CPUID(0)` / extended leaves | Highest basic leaf 7 or 1; extended limit `0x80000001`, with a separate handler for that leaf |

Source: [D-cpuid]. These values describe the inspected implementation, not a
recommended Forge CPU identity.

**Architectural distinction:** Intel specifies separate feature enumeration for
SSE4.2 and AVX. Its AVX detection procedure requires AVX, OSXSAVE and enabled
XMM/YMM state through `XGETBV(0)`; XSAVE reporting must also agree. That procedure
does not replace the separate SSE4.2 check. Treat the reported CRT's use of a
legacy SSE4.2 instruction after AVX detection as a runtime-specific expectation
requiring qualification, not as a universal inference from the AVX bit.
[P-intel-basic]

Encoding also matters: Intel's `PCMPISTRI` entry assigns legacy `PCMPISTRI` to
SSE4.2 and VEX `VPCMPISTRI` to AVX. Daisy's `VEX_UNOFFERED` exclusion includes the
VEX string-comparison forms, so its comment that these are unoffered features
cannot itself establish architectural coverage of an advertised AVX capability.
The corrective legacy-string veto and the larger certification count do not
settle that distinct coverage question. [P-intel-strings] [D-cpu-qualification]

The pin exposes additional **source-observed consistency gaps**, without a new
execution claim: its lifter returns XGETBV's constant `EDX:EAX = 0:7` without
checking ECX or the selected profile, its CPUID handler has no state-enumeration
leaf `0xD`, and its Windows feature query reports
`PF_XSAVE_ENABLED` even when the image veto clears CPUID's XSAVE advertisement.
The CPUID handler also limits its highest basic leaf to 7 or 1. These observations
show why the SQLite mitigation must not be described as a complete agreement
among instruction support, state management and every reporting surface.
[D-cpu-xgetbv] [D-cpuid] [D-vm64] [P-windows-features]

#### Current Forge boundary

The audit examined production compiler/runtime/CLI sources at PR head
`3f34de1c`, the closed service catalogue, instruction classifiers and publication
gates, guest execution state, negative fixtures, and the existing architecture
contracts. Searches covered CPUID/XGETBV/XSAVE/XState, Windows processor-feature
and system-information queries, and host CPU-feature probes. The inventory
records the material files and search scope. Source inspection is not a new
execution of the existing fixtures. [F-comp1-head] [F-cpu-forms]
[F-service-catalogue] [F-cpu-negative] [F-executable-cpu-negative]

| Boundary | Current source or contract | Classification / implication |
| --- | --- | --- |
| CPUID and XGETBV | No supported lowering or guest feature policy found. Existing CPUID fixtures expect `LIFT_UNSUPPORTED_INSTRUCTION`, including an inferred leaf; executable admission rejects the unsupported reachable instruction. | Current supported-subset boundary; no observed false feature advertisement. [F-cpu-classifier] [F-cpu-negative] [F-executable-cpu-negative] |
| Guest versus host CPU | Guest decoding uses the x86_64 generic subtarget; native publication selects ARM64 output. No host-feature-to-guest-query passthrough was found. Neither choice is a guest CPU capability contract. | Preventive requirement before query support; host code-generation ability supplies no guest ISA promise. [F-cpu-decoder] [F-native-output] |
| Windows queries and CRT dispatch | `IsProcessorFeaturePresent`, `GetEnabledXStateFeatures`, `GetSystemInfo` and `GetNativeSystemInfo` are absent from the production service catalogue. Unsupported eager imports reject standalone publication, including imports not reached by the recovered group. | Current explicit rejection. Future translated CRTs and application resolvers must receive a qualified, consistent guest view. [F-service-catalogue] [F-eager-admission] [F-provider] |
| Instruction forms and FP/vector state | The classifiers admit selected integer/control/memory forms. Operand modeling and the execution ABI contain general registers and flags, without guest XMM/YMM/x87/MXCSR state; FP/vector service values explicitly require additional lowering. | Intentional unsupported scope, not an implemented vector-preservation defect. A family-wide feature bit cannot be inferred from a few accepted forms. [F-cpu-forms] [F-cpu-operands] [F-cpu-context] [F-service-values] [F-lifting] |
| Modules, threads and transitions | Bounded callbacks and explicit execution authority exist; general multi-image execution, dynamic loading and managed guest concurrency remain outside the current admitted scope or future work. | CPU policy must fit those owners when their consumers need it; no current cross-module/thread feature disagreement was established. [F-runtime] [F-exec] [F-conc] [F-provider-pair] |

**Audit conclusion:** no concrete existing Forge CPU-reporting defect was found
within this source scope. The missing policy is a preventive architectural
requirement for future capability advertisement; extended state, translated CRT
dispatch, additional modules and thread-specific enablement are future
integration concerns. Do not label unsupported query/vector functionality a
current regression or infer absence of every possible defect from this audit.

Existing EXEC research already identifies missing x87/SIMD/MXCSR state, and
CONC's proposed design already calls for future CPUID exposure to agree with
the admitted CPU and memory model. CPU.1 should refine these existing owners;
neither proposal is an implemented capability contract. [F-exec] [F-conc]

Conservative admission remains essential. Masking an optional feature changes
cooperative runtime dispatch; it does not stop a binary from executing that
instruction unconditionally or after a different probe. An unsupported form
in the recovered admitted graph must still reject under Forge's current
contract. A future proof that a feature-dependent branch is unreachable would
need its own recovery and admission justification; merely clearing a CPUID bit
does not supply that proof. Unresolved code and later module entry remain
separate admission boundaries. [F-lifting] [F-program] [F-cpu-classifier]

A closed AOT artifact can be qualified for bounded use of a feature while Forge
rejects other binaries requiring unsupported forms. CPU.1 must state the scope
of that promise and account for every path admitted under its chosen profile.
Qualifying such an artifact establishes its declared behavior; complete
instruction-family coverage remains a separate claim.

#### Minimum future contract and preliminary invariants

CPU.1 should define behavior and evidence before selecting a representation.
For the first intended consumer, specify CPUID basic/extended leaf limits,
subleaf selection, feature bits and unsupported-query behavior; XGETBV's enabled
state and selector/fault rules; exposed Windows query semantics; the associated
instruction forms and effects; and the state owned at guest/native, callback,
thread and module boundaries. Intel's state-enumeration leaf `0xD` and the
XSAVE/XRSTOR obligations matter if XSAVE is advertised. `XGETBV` is not an
unconditionally valid constant-return query: its permitted indexes and faults
depend on the enumerated/enabled facilities. [P-intel-basic] [P-intel-xgetbv]

Windows reports need semantic agreement, not identical integers. For example,
`IsProcessorFeaturePresent` uses API-specific constants (XSAVE 17, SSE4.2 38,
AVX 39, AVX2 40) and version/detection rules; `GetEnabledXStateFeatures` describes
enabled state. Later per-thread XState APIs can intentionally expose a narrower
thread state. CPU.1 may exclude those later APIs from its initial scope, but
cannot silently replace their meanings with host answers. A negative result
permitted by a documented Windows version is not automatically a contradiction.
[P-windows-features] [P-windows-xstate] [P-windows-thread-xstate]

System architecture identity is another distinct query contract. Microsoft's
`GetNativeSystemInfo` documents an emulated x86/x64 view in relevant ARM64
configurations. A future Forge implementation must qualify the chosen Windows
view instead of deriving it solely from its native output target.
[P-windows-native-system]

The following are **recommended eventual architectural requirements**. Their
adoption belongs to CPU.1 and the owning contracts; COMP.1a implements none of
them and selects neither a production registry nor a final virtual CPU model.

| ID | Proposed invariant | Architectural disposition and qualification boundary |
| --- | --- | --- |
| CPU-I1 | Guest-visible capabilities describe supported guest execution semantics. | Adopt before exposing queries. Host facilities may inform native implementation choices; they are insufficient evidence for guest feature claims. |
| CPU-I2 | Independently exposed reporting mechanisms agree according to their documented meanings and scope. | Adopt. Reconcile CPUID leaves/subleaves, XGETBV, Windows queries and any published runtime view. Distinguish supported from enabled state, API version and any explicitly modeled per-thread differences. |
| CPU-I3 | A capability's advertisement accounts for its instruction, state and execution obligations. | Adopt. Qualify operand/encoding variants, flags, faults, vector lane effects, FP control/status, save/restore and transition ownership. A count of tested forms or successful host SIMD operation is insufficient. |
| CPU-I4 | Architectural dependencies and runtime-specific expectations have separate provenance. | Adopt the distinction. Record ISA requirements from primary manuals and compatibility expectations for identified CRT/toolchain/application versions; the SQLite report is not a universal AVX-to-legacy-SSE4.2 rule. |
| CPU-I5 | Capability policy covers admission of additional guest modules and the lifetime of cached dispatch decisions. | Adopt before a consumer combines capability dispatch and module admission. Existing guest code must not retain a selected path after a late module silently weakens its supporting profile. A stable process view is a conservative candidate, not a selected implementation. |
| CPU-I6 | Unsupported optional behavior cannot become successful but incorrect execution. | Adopt; extends existing explicit-failure policy. Require supported semantics or the specified rejection/fault outcome, with no invented successful query, result or state update. |
| CPU-I7 | Feature masking does not replace instruction and execution admission. | Retain now and adopt explicitly in the future contract. Validate unchecked instructions and every newly admitted entry/module independently of whether the binary queries features. |

These requirements are derived from the failure above, the primary contracts
and Forge's admission/execution boundaries. CPU-I3 does not require preserving
every register across every ABI call: the boundary's actual preservation rules
govern. Windows x64 preserves XMM6–XMM15 across ordinary calls, while upper YMM
portions are volatile; invisible implementation transitions and suspended guest
contexts have different obligations. FP control, status and rounding behavior
also need declared ownership instead of accidental inheritance from native
code. Ordinary-call fixtures must use ABI-valid MXCSR controls (standard values
unless the callee agreement or API permits otherwise); its status bits are
volatile across those calls. Nondefault-environment retention belongs in an
invisible-transition or explicitly agreed environment fixture.
[P-windows-x64-abi] [P-windows-xstate-context] [F-program] [F-exec]

## 5. Capability and maturity matrix

The requested categories describe the **available evidence for a bounded
capability**, not a global quality score. **Implemented and author-verified**
includes a reported execution whose limits are stated. **Partially implemented**
does not imply a working example is absent. **Unsupported** refers to an explicit
boundary; **unknown** means the reviewed evidence does not settle the question.
No behavioral cell is upgraded to independently verified by this investigation.

| Capability | Daisy at the pin | Forge at the pin | Evidence / limiting distinction |
| --- | --- | --- | --- |
| CPU AOT to native ARM64 | Implemented and author-verified for small x86/x64 programs | Implemented and author-verified for the admitted x64 subset | [D-arm64] [F-readme]; neither establishes general application compatibility |
| Windows x86 guest | Implemented and author-verified for selected examples | Unsupported; architectural readiness assessed | [D-arm64] [F-arch]; the hypothetical profile is not an accepted implementation commitment |
| Windows x64 guest | Implemented and author-verified for selected examples; larger coverage partial | Implemented and author-verified for selected functions/executables | [D-arm64] [F-lifting] |
| x86_64 Mac output | Implemented and author-verified; Rosetta may execute it on Apple Silicon | Unsupported in the current native executable path | [D-readme] [F-readme] |
| General indirect control flow | Partially implemented via recovered block maps, lookup and selected special cases | Partially implemented through proved target/callback populations | [D-lift] [F-program]; neither covers arbitrary generated code |
| FP/SIMD | Partially implemented, with substantial reported differential coverage | Unsupported beyond the current documented lifting subset | [D-certify] [F-lifting]; x87 extended precision and effects remain separate obligations |
| Guest CPU capability reporting | Partially implemented: image-dependent CPUID policy and a reported CRT-dispatch correction, with remaining state/query consistency gaps | Unsupported query instructions/APIs; future contract proposed | Section 4.6; supported forms, advertised features and enabled state require separate evidence |
| Guest reservation/commit/protection | Partially implemented with source-observed approximations | Partially implemented; general VM operations architecturally planned | [D-vm32] [D-vm64] [F-memory] |
| Native threads, callbacks and fibers | Partially implemented; small x64 execution examples reported | General guest concurrency/fibers unsupported; bounded callbacks implemented | [D-arm64] [D-thread64] [F-runtime] [F-conc] |
| Full x86 shared-memory ordering on ARM64 | Unsupported by the documented ordinary-access policy | Unsupported currently; proposed shared-access architecture | [D-arm64] [F-conc]; no detailed concurrency protocol is accepted or enabled |
| Windows exceptions/unwinding | Partially implemented, differing x86/x64 paths | Unsupported general dispatch/unwind; managed terminal-fault contract implemented | [D-arm64] [D-seh64] [F-exec] [F-fault] |
| Multi-image loading and native/guest composition | Partially implemented, with source paths for imports, exports, forwarders and TLS attach | Architecturally planned; reference fixture author-verified | [D-loader64] [F-provider-pair] |
| Native CRT and original runtime code | Partially implemented across multiple CRT families | Bounded legacy CRT implemented; qualified hybrid composition planned | [D-crt32] [D-crt64] [F-provider] |
| Filesystem, networking, registry, COM, process services | Partially implemented; per-API fidelity varies | Broad platform support unsupported; narrow catalogue services implemented | [D-files64] [D-net64] [D-reg64] [D-com64] [F-runtime] |
| Direct3D 9/11/12 | Partially implemented; selected graphical behavior author-reported | Unsupported | [D-d3d9] [D-d3d11] [D-d3d12]; API-family presence is not API completeness |
| DirectDraw/OpenGL | Partially implemented; v1.2 claims and source paths | Unsupported | [D-ddraw] [D-gl] [D-release] |
| Audio/input/Steam integration | Partially implemented | Unsupported | [D-audio] [D-package] [D-readme] |
| Native app packaging | Implemented and author-reported | CLI/native executable publication implemented; app product packaging unsupported | [D-package] [F-readme] |
| Runtime shaders | Partially implemented on-demand conversion/compilation and caching | Architecturally unselected; no graphics implementation | [D-package] [D-d3d11] [D-d3d12] |
| General JIT/self-modifying CPU code | Unsupported; selected patterns and fallbacks are partial exceptions | Unsupported | [D-arm64] [D-readme] [F-lifting] |
| Sustained native ARM64 game qualification | Unknown; inspected reports do not establish Q4/Q5 for the pinned release | Unsupported at current application scope | Section 6 |
| Comparable end-to-end performance | Unknown | Unknown | Section 7; no common corpus was executed |
| Commercially permissive project license | Unsupported by the published noncommercial grant | Independently verified as a source/license fact | [D-license] [F-license]; input and third-party rights remain separate |
| Versioned embeddable execution interface | Unknown as a stable public contract | Implemented native C ABI and runtime-only build; supported subset bounded | [D-readme] [F-runtime] [F-design] |

## 6. Correctness and application qualification

### Instruction and runtime evidence

Daisy's certifier is a substantive strength. It compares nonfaulting machine
state including general registers, defined flags, memory, vector values,
branch outcomes and selected x87 state; it uses deterministic case generation
and deliberate comparison controls. Two historical reports must be accounted
for; the later one expands the aggregate corpus rather than superseding the
provenance of the earlier result. [D-certify] [D-cert-controls]

| Report and associated revision | Forms | States per form | Paired state comparisons | Evidence classification and scope |
| --- | ---: | ---: | ---: | --- |
| Architecture note introduced at `0089f853d4c4ada2b082b9df7e70e0f2849106ce` (committer metadata November 29, 2026 UTC); earlier x87/branch commit `28cf2f58` also reports 2,063 forms | 2,063 | 16 | 33,008 | **Author-reported**: no differing or unlifted forms in that reported run; integer, flags, string/stack, SSE/SSE2, selected x87 and branch observations. [D-arm64-original] [D-cert-x87-commit] |
| AVX/AVX2/FMA/BMI1/BMI2 implementation commit `5476aadb019369d3114b5a5f2f320ede2594027b` (author/committer metadata December 3, 2026, 02:45:47 UTC) | 3,283 | 16 | 52,528 | **Author-reported** factors and agreement with x86; 52,528 is their arithmetic product, not a separately recovered run transcript. The total includes earlier forms and added vector/BMI cases, not 3,283 AVX-only forms. [D-avx-commit] [D-cert-avx-history] |

These are associated **reporting revisions**, not independently verified exact
tested working trees. Neither narrative supplies complete raw receipts binding
the executable, inputs, toolchain and output to a tested commit. Commit dates
are metadata, not verified execution or publication times; the later timestamp
is December 2 at 21:45:47 in America/New_York. The original architecture note
remains byte-identical at the final pin, preserving the earlier result. Its
surviving count must not hide the later published expansion.
[D-arm64-original] [D-arm64] [D-avx-commit]

`5476aadb` is an ancestor five commits before the final pin `886245e`. Its
certifier, both harnesses and guest CPU header are unchanged at the pin, but
the production lifter and ARM64 glue changed. Matching test-source identities
do not establish a final-pin rerun. The inventory retains these historical
identities and comparisons. Current source also contains vector and callback
fixtures; their presence alone is not a new execution result.
[D-cert-avx-history] [D-cert-a64-history] [D-cert-x86-history]
[D-cpu-header-history] [D-lift-avx-history] [D-glue-avx-history]
[D-revision] [D-callback-test] [D-avx-test]

The following limits apply to the interpretation of both reports; later-only
coverage changes are identified explicitly:

- The earlier architecture note explicitly names Rosetta; the later certifier
  documents the local Apple-silicon/Rosetta workflow, while its commit report
  identifies the reference only as x86. The separate x86 harness can execute
  on an Intel Mac, but no native-Intel comparison receipt was inspected.
  Neither historical result establishes a native-Windows oracle. Comparing two
  translated paths can miss shared assumptions.
- Selected flags/FP observations are masked or normalized. The x87 model uses
  doubles and its certificate uses 53-bit precision; it does not establish full
  80-bit arithmetic or every MXCSR exception effect.
- The x86-mode reference construction does not establish all 32-bit
  segmentation and mode-specific behavior.
- The comparator accepts matching fault categories before comparing resulting
  registers or memory. It therefore does **not** certify precise fault state or
  partial progress. These require dedicated context/effect fixtures.
- The larger corpus adds YMM-upper-half checks, but its AVX cases are added only
  in the 64-bit generation path. Its total does not establish equal 32-bit AVX
  coverage. Fixed 16-state sampling, selected encodings and assembler-dependent
  surviving cases do not establish all ISA forms or all possible inputs.
- CPUID/RDTSC and FP exception flags are explicitly excluded. The isolated
  ARM64 harness stubs production CPU-query support and dispatch. Neither result
  qualifies feature advertisement, Windows feature APIs, CRT dispatch, module
  admission or application correctness; the later SQLite incident is a
  concrete reason to test those integration boundaries separately.

These are source-inspected boundaries, not results from mutating or running
the Daisy tests. [D-certify] [D-cert-compare] [D-cert-oracle] [D-cert-native]
[D-arm64]

The early certifier's exclusions and comparator are retained at their original
revision. Later source adds Rosetta-specific accommodations, including selected
flag masks, NaN-sign normalization, constrained shift inputs and unlocked x86
references for selected misaligned locked operations. Those single-thread
comparisons do not qualify atomicity or memory ordering. These are disclosed
oracle boundaries, not grounds to discard the substantial instruction-state
evidence. [D-cert-early] [D-cert-early-compare] [D-cert-avx-history]
[D-cert-a64-history]

The architecture-differential script rejects nonzero runs and changed textual
output, with a separate source-native console reference and a changed-output
control. Window cases can be excluded and an explicit build-only mode exists.
Recorded Windows expectations for a fault fixture are useful but distinct from
running the complete suite against Windows. Source includes a mixed integer/FP
callback test with a wrong-mask control. Give these strengths credit while
preserving their oracle and execution scope. [D-diff] [D-callback-test]

Forge's older documented Unicorn function check primarily compares RAX; that
layer should learn from broader state comparison. Forge also has whole-executable
observations, baseline/O2 variants, selected native Windows and pinned Wine
references, stage receipts, input identities, negative controls and a regression
gate. These are complementary strengths. Extend state/effect coverage inside
that infrastructure instead of replacing it or declaring either test collection
a proof of whole-application correctness. [F-function-test] [F-testing]
[F-regression]

### Independent CPU capability qualification proposals (COMP.1a)

These are **independently formulated, unrun research scenarios**, not new tests,
borrowed Daisy fixtures or implementation commitments. Keep each executable
small, give it a distinct result and branch/state record, inspect its actual
instructions/imports, and pin compiler flags, Windows version and CPU/state
observations. Reuse Forge's existing staged evidence, baseline/O2 comparison and
structured rejection checks. Current Forge should reject cases requiring its
unsupported queries or FP/vector forms; a future supported outcome needs the
named prerequisites. [F-testing] [F-evidence] [F-cpu-negative]

The reference establishes documented relations and defined effects. Forge's
virtual profile need not numerically equal the reference machine's CPUID values.
Use native x86 Windows with the required feature enabled for instruction/ABI
observations; record unavailable reference features as unavailable, never a pass.
For policy combinations, use an independently specified query transcript or a
controlled reference profile and state its limits. Synthetic query inputs can
test dispatch logic but do not qualify actual CPUID execution.
[P-intel-basic] [P-intel-xgetbv] [P-windows-features]

| Scenario | Required behavior | Reference oracle | Expected supported or rejected outcome | Prerequisites | Owning future subsystem |
| --- | --- | --- | --- | --- | --- |
| **CPU-Q1: feature-dependent dispatch** | An original scalar/optional-operation dispatcher records queries, selected branch and a distinguishable result. Include a separately specified runtime-style dependency on a legacy string operation, keeping it distinct from the architectural AVX predicate. | Intel detection/instruction rules plus native Windows results from the owned fixture. Any later real CRT comparison pins that CRT and producer version; the Daisy report supplies no universal expected branch. | Current probe-containing program rejects. Future admitted profile selects only a qualified branch and produces the reference result; unsupported reachable branches still reject. | Selected query/profile scope and one bounded instruction consumer; actual emitted branch/instruction inspection. | Compiler admission and runtime compatibility policy; CPU.1 qualification. |
| **CPU-Q2: reporting consistency** | Query basic/extended maxima, relevant leaf/subleaf bits, valid XGETBV indexes and Windows feature/state APIs; repeat in the same process. Gate XGETBV normally and put invalid-selector/disabled-state cases in separate negative fixtures. | Intel CPUID/XGETBV rules and Microsoft query/version definitions; native Windows observations under a recorded enabled-state profile. | Current queries/imports reject. Future supported answers satisfy the documented relationships; unsupported selector/fault semantics reject until qualified, rather than return fabricated successful values. | The selected query surfaces, declared Windows API version and fault boundary if negative execution is supported. | Compiler query lowering, Win32 services and existing execution/fault owner. |
| **CPU-Q3: advertised feature with an unsupported form** | Exercise required register and memory forms within a named feature and their state effects. Enumerate legacy/VEX obligations separately for the selected profile. A test configuration deliberately lacks one required form while advertising the feature. | Primary instruction definitions and native x86 Windows state/effect observations; admission diagnostics for the deliberately unsupported case. | An incomplete admitted path cannot publish as supported. Reject the artifact or prove the unavailable path excluded under the declared profile; a few passing forms cannot certify the family. | Form-level requirement inventory and a bounded feature consumer; no generic registry required. | Compiler semantics/admission with CPU.1 evidence ownership. |
| **CPU-Q4: unchecked instructions and bypass** | Execute an optional instruction without any feature query. Separately bypass a guarded path through another admitted entry; include similar bytes in data as a recovery control. | Defined instruction behavior on a capable reference, plus Forge's independent reachability/admission rules for unsupported cases. | Current unsupported form rejects regardless of feature masking. Future success requires actual supported semantics and valid entry proof; hidden bits cannot authorize a fake result or ignored instruction. | Existing recovery/publication harness; new query support is unnecessary for the unchecked variant. | Compiler recovery and translation admission. |
| **CPU-Q5: extended state across calls and callbacks** | Seed distinguishable XMM/YMM lanes and selected FP control/status; cross an ordinary guest API call, a nested callback and an invisible native helper in separate variants. Observe defined lane writes, arguments/results and required preserved state. | Microsoft x64 ABI and Intel state/instruction rules, observed on native Windows; preserve only the fields required by each boundary. Include a callee's legal volatile-lane clobber as a control. | FP/vector variants reject today. Future guest calls obey their ABI; invisible helpers preserve every unaffected guest value; callback return preserves correct nested effects without indiscriminate restoration. | Selected FP/vector semantics/state, a typed callback signature and the actual helper/bridge being qualified. | Existing guest execution state, compiler call lowering and runtime callback owner. |
| **CPU-Q6: additional guest module** | First select A+B and their common profile before either module executes; then compare their query views and dispatch results. In a separately deferred dynamic-loading variant, A probes and caches a choice before B is admitted, then repeats its cached path. B has different instruction requirements. | Explicit chosen process/profile contract plus native Windows module/dispatch observations for a compatible fixture. An incompatible synthetic module is judged against the admission contract, not forced to match a more capable reference CPU. | Current unsupported module/query composition rejects. Future compatible B preserves the established capability promise; incompatible B rejects before guest attach/entry side effects. A late load must not silently invalidate A's cached selection. | CPU.1 scope and the relevant RTP admission boundary; dynamic loading only when separately supported. | RTP module admission with compiler and guest-process policy. |
| **CPU-Q7: inconsistent-report negative controls** | Deliberately make the dispatcher claim usable AVX without required OSXSAVE/XCR0 XMM+YMM enables, expose a positive Windows feature unsupported by the guest profile, or supply divergent module-local answers. Also corrupt the recorded branch/result. Include AVX support present but state disabled as a valid scalar-fallback control. | Independent expected profile/relations from primary contracts and the owned fixture's exact output; each deliberate inconsistency must fail. CPUID.AVX alone with state disabled is a valid supported-but-not-enabled combination. | The inconsistent run/profile is rejected or marked a mismatch; the valid disabled-state profile passes by proving fallback. A positive optional-instruction result requires that branch to execute correctly; zero exit or scalar output alone is insufficient. Respect valid API-version and per-thread differences. | CPU-Q1/Q2 harness and a narrow test seam or transcript control; no production feature registry. | Verification/evidence owner with query-service owners. |
| **CPU-Q8: thread state and resumption** | When guest concurrency exists, query from two threads, seed distinct admitted vector/FP state, suspend between guest instructions, resume and check isolation. Test any explicitly admitted per-thread enablement separately. | Intel state rules, Windows context/XState contracts and native Windows observations with declared context masks. Ordinary call-clobber rules are not a suspension oracle. | Current unsupported thread/vector continuation rejects. Future resumption retains all admitted continuation state; query differences are allowed only by the declared thread-state contract. | EXEC/CONC suspension and state ownership, plus the selected vector family; deferred from the first CPU.1 slice unless its consumer requires them. | EXEC/CONC and existing guest-thread ownership. |

Sources for the scenarios' architectural and Windows obligations:
[P-intel-basic] [P-intel-strings] [P-intel-xgetbv] [P-windows-features]
[P-windows-xstate] [P-windows-thread-xstate] [P-windows-xstate-context]
[P-windows-x64-abi]. Scenario orchestration, rejection expectations and proposed
ownership are derived recommendations, not claims that Windows exposes the
same artificial inconsistent profiles or that Forge already implements them.
An initial CPU.1 contract may explicitly reject the later module/thread/context
variants; their future owners retain their own prerequisites.

### Application evidence and Q0–Q5

These labels are research classifications only:

| Level | Meaning |
| --- | --- |
| Q0 | Translation produced an artifact |
| Q1 | Application launches |
| Q2 | A meaningful functional state is reached |
| Q3 | Selected behavior matches an identified reference |
| Q4 | Representative sustained workloads pass |
| Q5 | Comprehensive scenario-based qualification for a declared scope |

Q5 does not mean all possible execution paths, inputs and schedules are proven.
Always attach version, patch set, guest/host architecture, workload, oracle and
duration. A title does not acquire a global level from one passing fixture.

| Inspected evidence | Defensible classification | Remaining limit |
| --- | --- | --- |
| ARM64 console/fault/SEH comparisons | Author-reported Q3 for selected observations | No COMP.1 execution or general Windows conformance |
| Historical Battlefield 2 journal | Q2 for documented world/briefing states, including a short run | Earlier Intel-oriented path; not a completed ARM64 game qualification |
| Historical DevilutionX journal | Q2 plus named menu/town/save/audio observations | No matched-reference Q3 or comprehensive playthrough established |
| C&C reports in open PRs #11/#12 | Contributor-reported meaningful gameplay/skirmish/save observations for their patches | Not proof those changes or results belong to pinned main |
| GUI application farm | Q1; Q2 only when an actual meaningful state is described | Liveness/frame output is not reference rendering |
| CLI farm checks | Selected expected-output/round-trip observations, with each oracle qualified | Harness failure handling limits use as a regression gate |
| General sustained native ARM64 game correctness | Claimed breadth; insufficient inspected evidence for general Q4/Q5 | Does not imply all games fail or no private longer tests exist |

Sources: [D-arm64] [D-map] [D-game11] [D-game12] [D-farm]
[D-farm-inputs] [D-run64].

The GUI farm principally observes short runs, liveness, frame/fps markers or
screenshot size, rather than reference frame content. Its shell helper also
discards command return codes, and the script lacks an aggregate failure exit.
It is useful exploratory infrastructure, but a successful farm invocation is
not a strong qualification gate. User issue #45 illustrates the distinction:
the author reports frames/fps alongside a black window for one x86_64
conversion, and an earlier failure on ARM64. This is an unverified report,
not a compatibility statistic. [D-farm] [D-run64] [D-game-issue45]

### Detecting defects that appear late

The practical objective is to reach rare states and expose invalid effects,
not merely accumulate fifty hours of unattended rendering. Use independently
authored or appropriately licensed inputs; record actual successful scenarios
and preserve failures.

| Failure population | Proposed qualification method | Useful oracle |
| --- | --- | --- |
| Rare instruction/flag interaction | Generated instruction sequences and reduced binary regressions, baseline/O2 | Full defined state and memory effects; native-x86/Windows reference where applicable |
| Hidden control-flow destination | Entry/callback/indirect-transfer coverage inventory and deterministic branch inputs | Expected guest target and explicit unsupported outcome |
| Lifetime/reuse corruption | Repeated allocation, save/load, level/resource unload and re-entry | Neighbor sentinels, live-object counts, stable saved state and exact cleanup |
| Thread/callback race | Controlled schedules, bounded stress, aliases and callback nesting | Permitted event/outcome set, progress and resource ownership |
| Late application content | Legitimate checkpoints/save files and scripted replay from several milestones | State hashes and defined outputs; checkpoint provenance recorded |
| Rendering/input defect | Fixed input/camera sequence, resize/focus/fullscreen transitions | Reference images with justified tolerances plus game/UI state; not fps alone |
| Cold/warm resource divergence | Clean shader/resource cache, then cached rerun | Same semantic output and explicit missing-resource failures |
| Slow leak or accumulated state | Soak with repeated scenarios and teardown/restart | Memory/handle/resource trends and end-state invariants |

A small owned application should prove the harness can catch a deliberately
wrong late result before a game is added. Later choose a permissive game with
replay, test maps or scenario control; retain rights to the exact assets.
Save-state loading shortens access to late content but does not replace a full
startup-to-checkpoint run when history affects the bug. Combine checkpoint
coverage with lifecycle stress and occasionally longer end-to-end runs.
Deterministic replay reduces reproduction cost; it does not establish correctness
for unvisited states or all concurrent schedules.

## 7. Performance evidence and limitations

### Published observations

Daisy's ARM64 note reports an Apple M4 and medians of five runs. Selected values
are reproduced as factual measurements below; these are **author-reported**,
not COMP.1 observations. The note associates validation with macOS 26.5 but does
not tie the table to an identified measurement revision or supply complete
per-sample toolchain/input/thermal records. Its benchmark sources and driver are
inspectable. Both native columns are separately source-compiled macOS programs,
not executions of the original Windows PE. [D-arm64] [D-speed]

| Workload | Native ARM64 | Native x86_64 under Rosetta | Daisy x86_64 under Rosetta | Daisy ARM64 |
| --- | ---: | ---: | ---: | ---: |
| con32 | 0.004 s | 0.009 s | 0.015 s | 0.007 s |
| bench32 | 0.578 s | 0.641 s | 0.762 s | 0.697 s |
| bench64 | 0.586 s | 0.650 s | 0.716 s | 1.963 s |
| bench64 without qsort | 0.551 s | 0.577 s | 0.654 s | 0.461 s |

**Derived:** the different bench64 variants make callback cost a plausible
optimization target, not a controlled estimate of an isolated dispatch cost.
The shorter no-qsort result does not prove a translated application outruns
equivalent native code generally. Millisecond console examples do not isolate
startup, CPU, loader or scheduling costs. The note's approximately 190 ns
callback estimate and its fault-context timing claim require a dedicated
controlled experiment before becoming Forge requirements.

The speed driver's failure path is also material: it can print timings alongside
output differences and return success after failures. A future common benchmark
must gate each sample on validated output and stage success, not reuse the
script's process exit status as a correctness certificate. No values above are
promoted to an independently correctness-qualified performance result. [D-speed]

v1.2 reports reducing memory for one 27 MB game from more than 10 GB to 4.2 GB,
and memory-aware compile concurrency. That is a workload-specific claim, not a
bound. Issue #44 reports a failed v1.2 conversion with approximately 93 GB of
application-memory usage on an M1/16 GB system; its root cause and relationship
to compiler RSS are unverified. Neither a failed conversion nor different
programs' memory observations establish comparative throughput. [D-release]
[D-memory-issue]

| Metric requested by COMP.1 | Evidence and conclusion |
| --- | --- |
| Translation throughput | Build/rewrite paths and anecdotal times exist; no controlled common corpus or completed large-program distribution |
| Compiler peak memory | Sharding/resource scheduling and one author-reported improvement; conflicting workload report, no universal bound |
| Generated binary size | No comparable pinned size measurements retained here |
| Startup time | Tiny console wall times combine startup and execution; not isolated |
| CPU execution | Small-kernel author medians above; insufficient for application ranking |
| Indirect transfers/callbacks | Explicit block dispatch and bridge code; callback-heavy benchmark motivates focused measurement |
| Memory-access cost | Source reveals base-plus-offset/direct host addressing versus Forge checked/proved access; no equivalent-semantics measurement |
| Multithreaded performance | No cross-project measurement with an agreed x86 memory contract |
| Graphics overhead | Qualitative rendering reports and instrumentation; no controlled frame-time/quality comparison |
| Incremental rebuilds | The 32-bit build retains per-module outputs; the 64-bit driver recreates work/object trees in reviewed paths. Measure these separately |

Source for the build distinctions: [D-build32] [D-build64].
Forge's existing MEM measurements concern its own selected mechanisms and
revisions; they are not Daisy comparisons. [F-memory-measurements]

### Proposed common experiment, not run

Start with **independently authored CRT-free Windows x64 fixtures** that both
translators actually admit. The same PE bytes, inputs and native Windows oracle
must be used on both sides. Record every compiler/runtime revision, PE/data hash,
flags, host model, macOS/SDK version and actual Mach-O architecture. Detect
Rosetta involvement in the main process and helpers. Use properly permitted,
isolated macOS execution; no maintainer-workstation binary launch is authorized
by this report.

| Corpus slice | Defined observation | Availability gate |
| --- | --- | --- |
| Integer arithmetic, branches and direct calls | Result digest, exit status, relevant memory | Current shared admission intersection; reject a fixture if either translator does not support it |
| Static bounded switch and function table | Selected target sequence and result | Matching supported indirect-transfer forms |
| Private byte access/aliasing | Digest and unchanged sentinel regions | Same declared alignment, accessibility and alias semantics |
| Callback-heavy sorting or enumeration | Stable result plus exact callback count/effects | Both native bridges support the same guest callback ABI; do not silently substitute host-only work |
| Page operations and threaded exchange | Protection/fault/event observations and allowed outcomes | MEM/EXEC/CONC prerequisites first; not in the initial timing corpus |
| One additional guest image | Imported code/data identity, relocation and lifecycle | Forge's RTP.4a implementation; use its existing provider-pair contract |

Run at least five cold conversions and enough warm repetitions to report sample
dispersion; retain every raw sample and command. Measure analysis, emission,
native compilation, linking, peak RSS and artifact size separately from startup
and steady execution. For short programs, batch work rather than interpret timer
noise as speedup. Separate cold conversion, warm cache, changed-runtime rebuild
and changed-guest rebuild. Validate before timing and again after each timed run.
Record failures as admission/build/runtime/timeout/mismatch outcomes with no
performance ratio. Match graphics settings and output before frame-time
comparison. This corpus design is ready for a later qualification task; it is
not a claim that the fixtures were authored or run here.

## 8. Engineering and maintainability

Daisy's division into binary/rewrite tooling, 32-bit and 64-bit runtimes, legacy
Mac integration, application conversion and focused tests is visible and useful.
Its packaging and feedback path reach considerably farther toward a usable
product than Forge's CLI. The costs visible in source are duplicated guest-width
marshalling, selected global runtime state, different build-cache policies, and
historical documents that no longer describe the default path. These observations
identify specific maintenance obligations; file length, Python/C choice,
repository age and development speed are not quality scores. [D-readme]
[D-build32] [D-build64] [D-package] [D-loader64]

Forge's compiler/runtime separation, service signature catalogue, versioned C ABI,
explicit memory ownership and structured failure codes have tangible purposes:
they make unsupported admission visible, keep a guest pointer distinct from its
backing, and give tests a shared contract boundary. Its historical-evidence
mechanism prevents an old passing receipt from silently qualifying changed code.
These benefits are source-observed design properties and test infrastructure,
not proof that Forge lacks defects. [F-design] [F-runtime] [F-diagnostics]
[F-evidence]

The inspected Daisy tree contains focused test scripts but no checked-in GitHub
Actions workflow. That establishes only the visible repository automation
boundary; it does not establish the absence of private or external CI. Forge
checks in native, sanitizer, quality and Windows/Wine reference workflows.
The existence of those workflows is not a claim that COMP.1 ran them or that
all their targets prove application compatibility. [D-revision] [F-ci]

**Simplification opportunities for Forge:**

- Keep one provider path for existing native services; do not require a provider
  manifest or wrapper until a second implementation is a real consumer. RTP.3
  already says this. [F-provider]
- Defer a generic guest-architecture registry. Preserve width/ABI distinctions now
  and introduce a second profile only when x86 admission is implemented.
  Daisy's separate x86/x64 paths illustrate the work that must remain
  architecture-specific, not a reason to duplicate Forge's memory core.
  [F-arch] [D-readme]
- Test a limited recovery addition before designing a universal binary
  discovery engine. Keep explicit ambiguity and publication failure.
- Instrument compile stages before introducing a cache service, distributed
  builds or a new IR. A bounded content-keyed artifact cache can be evaluated
  when actual repeated work is measured.
- Extend existing evidence and differential infrastructure for application
  observations; avoid a parallel definition of passing results.

The costs that should **not** be removed for expediency are guest page authority,
coherent mutable state ownership, recoverable provenance and fail-closed
unsupported execution. The reviewed source provides concrete failure scenarios
for each, rather than a solely theoretical argument for more abstraction.

## 9. Implications for Forge's roadmap and differentiation

| Area | Evidence-supported distinction today | What remains an aspiration |
| --- | --- | --- |
| Compatibility | Daisy has a much broader runtime/product surface; Forge has a bounded console/function execution subset | Broad Forge Windows/game compatibility |
| Semantic fidelity | Forge makes admission, ownership and observable effects explicit; Daisy has demonstrable approximation paths and useful differential coverage | General superiority of either translator's output correctness |
| Optimization | Forge controls LLVM IR directly; Daisy has working block C generation and measured small examples | Faster Forge applications or a universal advantage from direct IR |
| Extensibility | Forge separates core, platform policy and host mechanisms; Daisy supports more guest/output combinations now | Low-cost implementation of another guest/host profile |
| Diagnostics | Both preserve guest-location information; Forge has structured admission/readiness codes, Daisy has application logs and stop alerts | A complete source-level debugger or perfect asynchronous fault attribution |
| Embedding | Forge has an explicit native C ABI and runtime-only build | Broad provider/plugin ecosystem and stable general-purpose binary embedding |
| Licensing | Forge-authored code is commercially permissive; Daisy's published grant is noncommercial | Rights to distribute arbitrary translated applications or all dependencies |
| Qualification | Forge retains structured reference evidence; Daisy reports broad instruction comparisons and real application observations | Q5 completeness or proof that a game cannot fail late |

Evidence: [F-design] [F-diagnostics] [F-provider] [F-license] [D-readme]
[D-arm64] [D-package] [D-license].

**Immediate:** preserve the accepted memory sequence and managed-execution
restriction; add the page-boundary, missing-API and callback/lifetime scenarios to
the milestones that already own them. Proceed from RTP.4a.0's reference evidence
to the proposed minimal image composition subject to its existing dependencies.
Do not mistake Daisy's source breadth for evidence that Forge can skip semantic
qualification. [F-memory] [F-conc] [F-provider-pair]

**Near term:** test whether bounded block recovery can remove a demonstrated
coverage obstacle without weakening target proofs. Investigate I/O handles,
completion and buffer ownership before selecting a broad filesystem or network
implementation. Add scenario-level output records to the existing test design,
beginning with console applications.

**Capability-triggered:** schedule CPU.1 before introducing optional ISA
advertisement that affects guest runtime dispatch, or the first concrete
query/CRT consumer needing that policy. It should connect current admission,
guest state and Windows query owners, preserving the module/thread boundaries
above. It is not an unconditional dependency of unrelated MEM, RTP, EXEC, CONC
or I/O work; the current bounded integer provider-pair does not acquire an
optional-CPU prerequisite. No existing feature-reporting defect was established
by this audit. [F-cpu-negative] [F-service-catalogue] [F-provider-pair]

**Later:** choose shader policies, graphics/audio scope, application packaging and
game corpora when memory, callbacks, lifecycle and I/O can support them. Product
integration is a separate body of work; it is not supplied automatically by a
correct CPU translator. The report does not request graphics implementation,
general JIT support, API-for-API parity, or a switch away from LLVM IR.

## 10. Decision ledger

Confidence applies to the stated finding. Source confidence may be high while
performance or workload applicability remains unknown.

| ID | Finding and provenance | Confidence | Forge scope | Disposition and implication | Remaining verification |
| --- | --- | --- | --- | --- | --- |
| COMP-F01 | AOT native execution has implemented precedent and bounded reported success. [D-arm64] [D-release] | High for implementation; medium for reported scope | Compiler / strategy | **Retain** AOT direction; no novelty or superiority claim | Independent permitted native runs |
| COMP-F02 | Block C dispatch reduces dependence on complete function structure. [D-lift] | High source; medium tradeoff | Recovery / lowering | **Investigate** a bounded recovery extension; **Retain** LLVM IR | Coverage, false-admission and cost comparison |
| COMP-F03 | Speculative rebasing/discovery can confuse numeric data and pointers. [D-lift] [D-rewrite] | High source; workload risk derived | PE recovery | **Retain** evidence/provenance gates; reject numerical coincidence as proof | Independent decoy-data and incomplete-metadata fixtures |
| COMP-F04 | Daisy's VM operations contain concrete guest/host page approximations. [D-vm64] [D-vm32] | High source | MEM.2a / MEM.2b | **Retain** guest-page authority and backing/view ownership | Native 4/16 KiB boundary scenarios and failure atomicity |
| COMP-F05 | Shared access ordering is not solved by locked instructions alone. [D-arm64] [P-llvm] | High documented; unrun | CONC / compiler events | **Refine** qualification populations; retain managed restriction | Litmus tests, aliases, mixed helper/native access |
| COMP-F06 | Callback/TLS/unwind/fiber paths need separate lifecycle qualification. [D-thread64] [D-seh64] [D-loader64] | High source; completeness unverified | EXEC / RTP | **Retain** explicit execution authority; **Accelerate** lifecycle fixtures at their owning milestone | Nested callbacks, detach, abnormal exit and reuse |
| COMP-F07 | Missing imports normally return generic values. [D-loader64] | High source | Admission / native services | **Reject** generic pretend-success behavior | Negative controls for output/state effects and API-specific errors |
| COMP-F08 | Native services plus translated modules are a practical implemented composition pattern. [D-loader64] | High source; bounded reports | RTP.4a | **Accelerate** the already scoped additional-image consumer | Execute existing provider-pair through Forge; no broader CRT promise |
| COMP-F09 | Current shaders use runtime conversion despite historical all-AOT policy. [D-map] [D-package] [D-d3d11] [D-d3d12] | High source | Future graphics policy | **Refine** AOT terminology by subsystem; **Defer** implementation | Cold-cache shaders, helper architecture, errors and invalidation |
| COMP-F10 | Historical author reports cover 2,063 × 16 and later 3,283 × 16 instruction-state comparisons; neither establishes final-pin rerun, complete ISA coverage or application correctness. [D-arm64-original] [D-avx-commit] [D-certify] | High source/provenance; medium reported results | Verification | **Refine** evidence dimensions, retain both results and add sequence/lifecycle scenarios | Independent Windows/hardware references, raw revision-bound receipts and sensitivity controls |
| COMP-F11 | No equivalent-workload cross-project performance evidence exists here. [D-speed] | High scope finding | Performance | **Investigate** only after correctness/admission overlap | Proposed corpus, raw samples and separated stages |
| COMP-F12 | Rebuild and compile-resource policies differ by path. [D-build32] [D-build64] | High source | Build pipeline | **Simplify** through measured incremental artifacts, not a new framework | Cache-key mutation tests and memory/throughput measurements |
| COMP-F13 | Two guest widths need ABI-specific work but not two conceptual memory owners. [D-readme] [F-arch] | High source; derived design | ARCH / MEM | **Retain** common core; **Defer** generic profile machinery | First x86 consumer and guest-layout tests |
| COMP-F14 | File/network/registry/COM breadth depends on handles, lifetimes and effects. [D-files64] [D-net64] [D-com64] | High source; derived sequencing | Future I/O / FS | **Introduce** bounded I/O ownership research | Completion, cancellation, close and buffer-retention contract |
| COMP-F15 | Visible packaging and debugging are valuable separate capabilities. [D-package] [F-diagnostics] | High source | Product / diagnostics | **Defer** app packaging; retain actionable current diagnostics | Repeat conversion, save preservation, architecture inventory |
| COMP-F16 | Published licenses differ; source inspection is not reuse authorization. [D-license] [F-license] | High text; specific legal uses unresolved | Sourcing / distribution | **Retain** independent permissive implementation; **Reject** unauthorized reuse | Rights/provenance assessment of any future selected artifact |
| COMP-F17 | Guest-visible capabilities must remain consistent with admitted instructions, state and runtime dispatch. Daisy reports AVX-selected CRT execution of an unlifted legacy SSE4.2 instruction; the pin adds a veto, with other source/query gaps remaining. Forge currently rejects the relevant probes and has no reporting defect established by this audit. [D-revision] [D-cpu-qualification] [D-cpuid] [F-cpu-negative] [F-service-catalogue] | High for inspected paths and primary contracts; medium for unreproduced SQLite report; future impact derived | Compiler admission, guest execution state, Win32 queries and RTP module admission | **Introduce** bounded CPU.1 contract qualification before optional capability advertisement affects dispatch; **Retain** conservative admission and existing milestone order | Identify first consumer/profile; qualify CPU-I1–I7 and selected CPU-Q scenarios against independent ISA/Windows references, including incompatible additional modules and inconsistent-report controls |

## 11. Prioritized follow-up tasks

These are proposed scopes, not new accepted milestones. Prefer incorporating
items 1–3 into existing task acceptance criteria. They do not block already
authorized MEM implementation or require repeating completed research.
The numbered scopes are not a new total milestone order; CPU.1 has the explicit
consumer trigger below.

### 1. Carry mixed-page and lifetime cases into MEM.2a/MEM.2b

**Priority:** immediate, within the existing sequence. **Dependencies:** the
stage that introduces the relevant page transition; the current backing/view
owner remains authoritative.

**Outcome:** source-confirmed pitfalls become independent Forge conformance
cases. Include adjacent guest pages sharing one host page; protect only one;
decommit/recommit a middle page; release an allocation next to a live one; aliases;
failed publication; and stale borrow, cache or native access authority after
address reuse. An ordinary guest integer address may legitimately name the new
allocation; this test must not promise temporal pointer safety absent from the
guest contract.

**Acceptance:** guest results, permitted faults and untouched sentinels match the
selected Windows contract; failure changes no unrelated state; tests exercise
the actual production paths on native ARM64 when those paths exist. Preserve
the current non-concurrent boundary. Simulated host granularity supplements
native qualification and is labeled separately.

### 2. Execute the existing provider-pair through Forge

**Priority:** next bounded RTP implementation, not a new runtime-sourcing survey.
**Dependencies:** RTP.4a's recorded memory, recovery and binding prerequisites;
RTP.4a.0 reference evidence.

**Outcome:** the independently authored EXE and one relocatable guest DLL share
the required imported code/data identities through Forge.

**Acceptance:** preserve all reference observations and decoy controls; reject
missing exports and unsupported lifecycle before publication; use one process
address-space owner; record a new native capture without overwriting historical
receipts. Do not add DLL TLS, general unload, dynamic plugins or full CRT support
to this slice. [F-provider] [F-provider-pair]

### 3. Strengthen qualification controls where new features land

**Priority:** ongoing acceptance work, not a new test framework.
**Dependencies:** the owning instruction/API/execution change.

**Outcome:** each new positive observation has a relevant sensitivity control.

**Acceptance:** wrong result, missing side effect, skipped execution, stale
reference, unexpected fallback and nonzero stage exit cannot pass. Test
instruction sequences and callback state in addition to isolated forms. Record
which FP state is observed and which oracle ran. A benchmark mismatch suppresses
its ratio. Extend the existing evidence machinery. [F-evidence] [F-testing]

### 4. REC.1 — Qualify bounded block recovery beyond existing function evidence

**Priority:** next focused compiler investigation. **Dependencies:** stable
current admission and an independently authored corpus; no graphics.

**Outcome:** determine whether bounded block/entry recovery improves useful
coverage while retaining explicit ambiguity, instruction extents and guest-PC
identity. Compare complete per-call-site target proofs with checked dispatch
through a validated module entry catalogue. Keep the question of execution-time
admission separate from merely adding another pattern recognizer. Compare with
current recovery before considering an implementation.

**Acceptance:** cover missing unwind metadata, immediate callback addresses,
bounded switches, shared tails, code-like data, numeric values resembling
pointers and unresolved destinations. Measure accepted/rejected populations,
time and peak memory. Every extra accepted entry has evidence; a heuristic
candidate does not become proof. Recommend one bounded change or retain the
current design. No C-backend rewrite or runtime interpretation is included.

### 5. IO.1 — Define handle, operation and guest-buffer ownership

**Priority:** before broad filesystem/network implementation; may run alongside
MEM implementation. **Dependencies:** read MEM/EXEC/CONC contracts; implementation
of asynchronous operations is not required.

**Outcome:** identify the common contract beneath files, pipes and sockets:
handle identity and reuse, shared file position, completion result, partial
transfer, retained buffer lifetime, close/cancellation, waits and terminal cleanup.
Separate Windows service policy from host mechanisms.

**Acceptance:** specify one synchronous file operation and one future overlapped
operation end to end, with invalid pointer, short transfer, pending close,
cancellation and completion-race scenarios. State which requirements are already
represented, which need a later milestone and which are deferred. Propose the
smallest filesystem slice with deterministic local fixtures. Do not create a
generic asynchronous framework or begin network implementation.

### 6. APP.1 — Specify reproducible application scenarios

**Priority:** after the next useful console application milestone.
**Dependencies:** stable execution and observable output; graphical scenarios
add window/input/audio/resource support later.

**Outcome:** extend the existing differential manifest design with input scripts,
checkpoints, output/state hashes, timeouts and resource observations.

**Acceptance:** the first owned/permissive console workload covers startup,
repeated work, save/reload or file state, failure and shutdown; a deliberately
wrong late result fails. The design explains deterministic game replay,
checkpoint comparison, image tolerances, event-sequence fuzzing and long-run
leak/lifetime tests without claiming exhaustive game correctness. Q0–Q5 remain
research labels unless separately adopted.

### 7. COMP.2 — Run a correctness-gated common performance corpus

**Priority:** once shared admission and permitted macOS execution are available.
**Dependencies:** section 7's gates and a suitable licensing basis for Daisy use.

**Outcome:** compare a small intersection, not two different demonstration apps.

**Acceptance:** identical PE/input hashes, independent oracle, observed process
architectures, separated stage timings/RSS/size, cold/warm rebuilds, repeated
samples and complete failures. Native-to-guest callback timing uses equivalent
work and counts. Unsupported cases have no ratio. Publish raw observations and
reproduction commands through the existing evidence model.

### 8. BUILD.1 / future graphics policy — Schedule only on a demonstrated consumer

**Priority:** deferred. **Dependencies:** measured repeated compilation for cache
work; a graphics consumer for shader policy.

**Outcome:** bound compile resource use and make artifact/execution policy clear.

**Acceptance:** for caching, mutate guest bytes, compiler/runtime inputs, flags,
target and toolchain identity and prove invalidation; measure wall time/RSS before
adding machinery. For graphics, specify CPU AOT separately from shader discovery,
runtime conversion, cache keys, helper architecture, licenses and missing-resource
failure. Neither subtask authorizes graphics implementation or generic guest JIT.

### 9. CPU.1 — Qualify a bounded guest CPU capability contract

**Priority and trigger:** complete this contract qualification before admitting
optional instruction-set capabilities whose advertisement affects guest runtime
dispatch. Start when a concrete CPU-query or translated CRT/application
dispatcher is proposed; an FP/vector ABI consumer also needs the relevant state
portion. Do not make it an unconditional blocker for unrelated MEM, RTP, EXEC,
CONC or I/O work. No immediate defect-fix task is recommended from the current
Forge audit; a later demonstrated defect should receive its own evidence and
priority.

**Dependencies:** this current-source audit; the existing instruction/recovery,
guest execution and service-catalogue contracts; primary ISA/Windows
documentation; a pinned intended runtime/compiler consumer; and the existing
evidence machinery. Native Windows and macOS ARM64 reference/target environments
are prerequisites for the selected future execution qualification. General
XSAVE, SIMD, resumable exceptions, threads, fibers or dynamic loading become
dependencies only where the selected capability or consumer requires them.
[F-program] [F-exec] [F-runtime] [F-evidence]

**Outcome:** a reviewed, behavior-level contract for one bounded guest profile,
with an explicit query/feature/state/admission mapping, profile lifetime,
unsupported outcomes and subsystem ownership. Separate architectural
dependencies from versioned CRT dispatch expectations. Decide the smallest
qualified consumer scope or retain rejection; do not select a general CPU model
or implement a production capability registry as part of this research task.

**Acceptance:** evaluate CPU-I1–I7 against the selected consumer; cover dispatch,
reporting consistency and unchecked/incompletely supported forms using the
independent CPU-Q scenarios. Define precise FP/vector and callback preservation
obligations where relevant, distinguish invisible transitions from guest calls,
and document how an incompatible additional module would be rejected before
entry. State which later thread/dynamic-module scenarios remain deferred and
why. No profile change may silently invalidate cached guest dispatch choices.
Retain baseline/O2, stage identity and negative controls. A claimed positive
optional-path result cannot pass if that path was skipped or mismatched;
fallback controls must prove the intended suppression and scalar result. No
Daisy implementation or test material is needed. [F-testing] [F-provider]
[P-windows-x64-abi]

## 12. Unresolved questions and blocked experiments

1. Which exact v1.2 ARM64 game scenarios were run, for how long, on which build,
   with which helpers? Release breadth and the older ARM64 status text do not
   settle this.
2. How much of a real program's successful behavior depends on generic
   missing-function returns, native substitutions, learned entries or manual
   changes? A successful run with these paths needs an explicit inventory.
3. Which shared accesses, callback crossings and exceptional exits preserve the
   required x86 event model? Atomics and thread creation alone do not answer it.
4. How much coverage does block-oriented recovery add to Forge's intended
   consumers, and what extra false-admission risk does it create?
5. What are the actual compile-time/RSS/runtime costs at equal semantics and
   input bytes? No native comparison was possible on this Linux research host.
6. Which shader/helper architectures and external dependencies occur in each
   finished app? The main Mach-O architecture is insufficient evidence.
7. Which published claims have reproducible raw receipts rather than narrative
   observations? Public reports inspected here do not supply Q5 qualification.
8. What rights basis applies to a future commercial comparative execution,
   selected upstream helper or distributed application? This report imports
   none of those materials and does not decide that legal question.
9. Which exact SQLite/CRT build and inputs produced the reported dispatch
   failure, and which valid feature/state profiles were tested? The corrective
   source and narrative establish a useful failure class without supplying a
   reproducible application receipt. Neither historical instruction count
   settles that question or establishes a final-pin certification rerun.
   [D-revision] [D-avx-commit]

**Not run as comparative research:** Daisy/Forge translation, native Darwin or
Windows execution, Rosetta checks, sanitizer execution, benchmarks and game scenarios. The source
review establishes architectural facts and named experiments, not their outcomes.
Local C++ format/lint/build commands require unavailable CMake/LLVM tools and
are not substitutes for these missing experiments. Publication CI, if run, is
repository validation of this documentation revision, not Daisy qualification.

## 13. References and reproduction

All repository source links below identify the exact inspected commit. Mutable
release/issue pages were read on December 7, 2026; the source inventory retains
their observed metadata and body digests without redistributing the bodies.
The inventory is a **source audit**, not an execution receipt or a claim of
current requalification.

COMP.1a adds the reviewed Forge PR head, historical Daisy file/commit identities,
commit-message digests, ancestry and source comparisons, and dated primary
documentation observations. The operative architectural sources are Intel SDM
revision 093 (September 2026): Volume 1 §§13.2/14.3 and chapter 21 leaf `0xD`;
Volume 2B's string-comparison entries; and Volume 2D's XGETBV entry. Microsoft
Learn pages are mutable and retain their retrieval date, URL/view and inspected
sections. Historical comparison equality does not upgrade a result to the final
pin. [P-intel-basic] [P-intel-strings] [P-intel-xgetbv]

Resolve and inspect the baselines in separate research directories:

```sh
git -C forge rev-parse 9f19919e39b1c236339aaa8182a42477f34cd2a6
git -C forge rev-parse 3f34de1c5f5ccb95122d5287f9825a8fcfa6b9e2
git -C daisy rev-parse 886245e9339aed815387677f688b4e1a5dc1ec1a
git -C daisy rev-parse 'v1.2^{commit}'
git -C daisy show --no-patch --format=fuller 5476aadb019369d3114b5a5f2f320ede2594027b
git -C daisy show 0089f853d4c4ada2b082b9df7e70e0f2849106ce:docs/ARM64.md
git -C daisy show 886245e9339aed815387677f688b4e1a5dc1ec1a:docs/ARM64.md
git -C daisy show 886245e9339aed815387677f688b4e1a5dc1ec1a:w64/natives.c
git -C forge show 9f19919e39b1c236339aaa8182a42477f34cd2a6:docs/guest-memory-architecture.md
```

Use Forge's existing `History.read(revision, path)` and `sha256` from
`docs/research/evidence_revisions.py` to compare every inventory entry with its
committed object in the corresponding checkout. Missing Git objects mean
incomplete evidence; never substitute a current working-tree file. Source
identity is not a behavioral result. No Daisy programs are executed by that check.
The checkout must also contain the historical commits recorded in the inventory;
fetch missing objects or deepen the research clone without changing its checked-
out baseline. For example, `git -C daisy fetch --unshallow origin` is appropriate
only for a shallow research clone.

From the Forge checkout, with a separately obtained Daisy source checkout:

```sh
DAISY_SOURCE=/absolute/path/to/daisy python3 -B - <<'PY'
import json
import os
from pathlib import Path
import subprocess
import sys

sys.path.insert(0, "docs/research")
from evidence_revisions import History, sha256

record = json.loads(Path(
    "docs/research/daisy-comparative-investigation-sources.json").read_text())
roots = {"RecastIR/forge": Path.cwd(),
         "nullmoth/daisy": Path(os.environ["DAISY_SOURCE"])}
count = 0
for project in record["projects"]:
    history = History(roots[project["repository"]])
    revision = project["revision"]
    assert history.commit(revision) == revision
    for source in project["files"]:
        raw = history.read(revision, source["path"])
        assert sha256(raw) == source["sha256"], source["path"]
        assert history.object_id(revision, source["path"]) == source["git_blob"]
        assert len(raw.splitlines()) == source["lines"]
        count += 1

historical = record["historical_commits"]
repository = roots[historical["repository"]]
history = History(repository)
for commit in historical["records"]:
    revision = commit["revision"]
    assert history.commit(revision) == revision
    raw = subprocess.check_output(["git", "-C", str(repository),
                                   "cat-file", "commit", revision])
    header, message = raw.split(b"\n\n", 1)
    assert sha256(message) == commit["message_sha256"]
    assert len(message) == commit["message_bytes"]
    fields = header.decode().splitlines()
    assert "tree " + commit["tree"] in fields
    assert [line[7:] for line in fields if line.startswith("parent ")] == commit["parents"]
for relation in historical["ancestry"]:
    assert history.is_ancestor(relation["ancestor"], relation["descendant"])
for comparison in historical["file_comparisons_to_pin"]:
    old = history.object_id(comparison["revision"], comparison["path"])
    new = history.object_id(historical["comparison_target"], comparison["path"])
    assert old == comparison["git_blob"]
    assert new == comparison["baseline_git_blob"]
    assert (old == new) == comparison["identical_to_final_pin"]
for result in record["certification_reports"]:
    assert result["instruction_forms"] * result["states_per_form"] == result["comparisons"]
    assert result["classification"] == "author-reported"
    assert result["exact_tested_revision"] is None
equivalence = record["capability_audit"]["baseline_equivalence"]
assert not History(roots["RecastIR/forge"]).changed_paths(
    equivalence["from"], equivalence["to"], equivalence["paths"])
print(f"Matched {count} committed file/revision identities and "
      f"{len(historical['records'])} historical commit records; no behavior was executed.")
PY
```

**Local validation:** the reproduction command matched 111 committed file/revision
identities (95 distinct repository paths), four historical commit records and
eight historical file comparisons. The documentation check resolved 148 reference
definitions, validated 118 pinned file links and their line ranges, and checked
41 local links across this report and the updated index. The 13 major sections,
17 decision records, nine follow-up scopes, seven CPU invariants and eight CPU
scenarios are present and consistent. `git diff --check` passed.
`python3 -B docs/research/test_evidence_revisions.py` passed all 21 tests, with
the required retained history available. Independent reviews of the CPU audit,
scenario/roadmap boundaries and certification history completed; their precision
findings were corrected. These are documentation/provenance checks, not execution
or qualification of Daisy, the proposed fixtures or either comparative workload.

[D-arm64]: https://github.com/nullmoth/daisy/blob/886245e9339aed815387677f688b4e1a5dc1ec1a/docs/ARM64.md
[D-arm64-original]: https://github.com/nullmoth/daisy/blob/0089f853d4c4ada2b082b9df7e70e0f2849106ce/docs/ARM64.md#L132-L178
[D-atomic]: https://github.com/nullmoth/daisy/blob/886245e9339aed815387677f688b4e1a5dc1ec1a/runtime/arm64/x86cpu.h#L228-L244
[D-audio]: https://github.com/nullmoth/daisy/blob/886245e9339aed815387677f688b4e1a5dc1ec1a/w64/game.m#L1-L199
[D-audio32]: https://github.com/nullmoth/daisy/blob/886245e9339aed815387677f688b4e1a5dc1ec1a/runtime/xaudio32.c#L1-L10
[D-avx-commit]: https://github.com/nullmoth/daisy/commit/5476aadb019369d3114b5a5f2f320ede2594027b
[D-avx-test]: https://github.com/nullmoth/daisy/blob/886245e9339aed815387677f688b4e1a5dc1ec1a/tests/arm64/avx_e2e.c#L1-L60
[D-build32]: https://github.com/nullmoth/daisy/blob/886245e9339aed815387677f688b4e1a5dc1ec1a/tools/build.py
[D-build64]: https://github.com/nullmoth/daisy/blob/886245e9339aed815387677f688b4e1a5dc1ec1a/tools/daisy64.py
[D-callback-test]: https://github.com/nullmoth/daisy/blob/886245e9339aed815387677f688b4e1a5dc1ec1a/tests/arm64/cbargs.py#L1-L67
[D-cert-a64-history]: https://github.com/nullmoth/daisy/blob/5476aadb019369d3114b5a5f2f320ede2594027b/tests/arm64/cert_a64.c#L20-L30
[D-cert-avx-history]: https://github.com/nullmoth/daisy/blob/5476aadb019369d3114b5a5f2f320ede2594027b/tests/arm64/certify.py
[D-cert-compare]: https://github.com/nullmoth/daisy/blob/886245e9339aed815387677f688b4e1a5dc1ec1a/tests/arm64/certify.py#L770-L832
[D-cert-controls]: https://github.com/nullmoth/daisy/blob/886245e9339aed815387677f688b4e1a5dc1ec1a/tests/arm64/certify.py#L730-L767
[D-cert-early]: https://github.com/nullmoth/daisy/blob/0089f853d4c4ada2b082b9df7e70e0f2849106ce/tests/arm64/certify.py#L1-L47
[D-cert-early-compare]: https://github.com/nullmoth/daisy/blob/0089f853d4c4ada2b082b9df7e70e0f2849106ce/tests/arm64/certify.py#L554-L611
[D-cert-native]: https://github.com/nullmoth/daisy/blob/886245e9339aed815387677f688b4e1a5dc1ec1a/tests/arm64/cert_x86.c#L1-L5
[D-cert-oracle]: https://github.com/nullmoth/daisy/blob/886245e9339aed815387677f688b4e1a5dc1ec1a/tests/arm64/certify.py#L1-L57
[D-cert-x86-history]: https://github.com/nullmoth/daisy/blob/5476aadb019369d3114b5a5f2f320ede2594027b/tests/arm64/cert_x86.c
[D-cert-x87-commit]: https://github.com/nullmoth/daisy/commit/28cf2f58d641cc569636de2d2385e28d4d338fb4
[D-certify]: https://github.com/nullmoth/daisy/blob/886245e9339aed815387677f688b4e1a5dc1ec1a/tests/arm64/certify.py
[D-com32]: https://github.com/nullmoth/daisy/blob/886245e9339aed815387677f688b4e1a5dc1ec1a/runtime/client_misc.c#L209-L219
[D-com64]: https://github.com/nullmoth/daisy/blob/886245e9339aed815387677f688b4e1a5dc1ec1a/w64/menu.h#L248
[D-cpu-header-history]: https://github.com/nullmoth/daisy/blob/5476aadb019369d3114b5a5f2f320ede2594027b/runtime/arm64/x86cpu.h
[D-cpu-qualification]: https://github.com/nullmoth/daisy/blob/886245e9339aed815387677f688b4e1a5dc1ec1a/pe2mac/lift_a64.py#L2291-L2299
[D-cpu-veto]: https://github.com/nullmoth/daisy/blob/886245e9339aed815387677f688b4e1a5dc1ec1a/pe2mac/lift_a64.py#L1555-L1569
[D-cpu-xgetbv]: https://github.com/nullmoth/daisy/blob/886245e9339aed815387677f688b4e1a5dc1ec1a/pe2mac/lift_a64.py#L1819-L1820
[D-cpu32]: https://github.com/nullmoth/daisy/blob/886245e9339aed815387677f688b4e1a5dc1ec1a/runtime/arm64/glue.c#L92-L233
[D-cpu64]: https://github.com/nullmoth/daisy/blob/886245e9339aed815387677f688b4e1a5dc1ec1a/w64/a64glue.c
[D-cpuid]: https://github.com/nullmoth/daisy/blob/886245e9339aed815387677f688b4e1a5dc1ec1a/w64/a64glue.c#L276-L298
[D-crash32]: https://github.com/nullmoth/daisy/blob/886245e9339aed815387677f688b4e1a5dc1ec1a/runtime/arm64/glue.c#L253-L285
[D-crt32]: https://github.com/nullmoth/daisy/blob/886245e9339aed815387677f688b4e1a5dc1ec1a/runtime/crt32.c
[D-crt64]: https://github.com/nullmoth/daisy/blob/886245e9339aed815387677f688b4e1a5dc1ec1a/w64/crt.c
[D-d3d11]: https://github.com/nullmoth/daisy/blob/886245e9339aed815387677f688b4e1a5dc1ec1a/w64/d3d11.m
[D-d3d12]: https://github.com/nullmoth/daisy/blob/886245e9339aed815387677f688b4e1a5dc1ec1a/w64/d3d12.h#L282-L316
[D-d3d9]: https://github.com/nullmoth/daisy/blob/886245e9339aed815387677f688b4e1a5dc1ec1a/runtime/d3d9_draw.m#L99-L204
[D-ddraw]: https://github.com/nullmoth/daisy/blob/886245e9339aed815387677f688b4e1a5dc1ec1a/runtime/ddraw.m
[D-diff]: https://github.com/nullmoth/daisy/blob/886245e9339aed815387677f688b4e1a5dc1ec1a/tests/arm64/diff.sh
[D-discovery]: https://github.com/nullmoth/daisy/blob/886245e9339aed815387677f688b4e1a5dc1ec1a/pe2mac/lift_a64.py#L2104-L2258
[D-farm]: https://github.com/nullmoth/daisy/blob/886245e9339aed815387677f688b4e1a5dc1ec1a/tools/farm.py
[D-farm-inputs]: https://github.com/nullmoth/daisy/blob/886245e9339aed815387677f688b4e1a5dc1ec1a/tests/farm.json
[D-fiber64]: https://github.com/nullmoth/daisy/blob/886245e9339aed815387677f688b4e1a5dc1ec1a/w64/a64glue.c#L302-L316
[D-files32]: https://github.com/nullmoth/daisy/blob/886245e9339aed815387677f688b4e1a5dc1ec1a/runtime/k32_files.c#L128-L179
[D-files64]: https://github.com/nullmoth/daisy/blob/886245e9339aed815387677f688b4e1a5dc1ec1a/w64/k32.c#L223-L286
[D-fls64]: https://github.com/nullmoth/daisy/blob/886245e9339aed815387677f688b4e1a5dc1ec1a/w64/k32.c#L541-L545
[D-game-issue45]: https://github.com/nullmoth/daisy/issues/45
[D-game11]: https://github.com/nullmoth/daisy/pull/11
[D-game12]: https://github.com/nullmoth/daisy/pull/12
[D-gl]: https://github.com/nullmoth/daisy/blob/886245e9339aed815387677f688b4e1a5dc1ec1a/w64/glcore.h#L1-L57
[D-glue-avx-history]: https://github.com/nullmoth/daisy/blob/5476aadb019369d3114b5a5f2f320ede2594027b/w64/a64glue.c
[D-heap64]: https://github.com/nullmoth/daisy/blob/886245e9339aed815387677f688b4e1a5dc1ec1a/w64/k32.c#L134-L183
[D-iocp64]: https://github.com/nullmoth/daisy/blob/886245e9339aed815387677f688b4e1a5dc1ec1a/w64/k32.c#L535-L537
[D-license]: https://github.com/nullmoth/daisy/blob/886245e9339aed815387677f688b4e1a5dc1ec1a/LICENSE
[D-lift]: https://github.com/nullmoth/daisy/blob/886245e9339aed815387677f688b4e1a5dc1ec1a/pe2mac/lift_a64.py
[D-lift-avx-history]: https://github.com/nullmoth/daisy/blob/5476aadb019369d3114b5a5f2f320ede2594027b/pe2mac/lift_a64.py
[D-lift-blocks]: https://github.com/nullmoth/daisy/blob/886245e9339aed815387677f688b4e1a5dc1ec1a/pe2mac/lift_a64.py#L1413-L1578
[D-loader-alias]: https://github.com/nullmoth/daisy/blob/886245e9339aed815387677f688b4e1a5dc1ec1a/w64/loader.c#L322-L354
[D-loader-bind]: https://github.com/nullmoth/daisy/blob/886245e9339aed815387677f688b4e1a5dc1ec1a/w64/loader.c#L202-L298
[D-loader-tls]: https://github.com/nullmoth/daisy/blob/886245e9339aed815387677f688b4e1a5dc1ec1a/w64/loader.c#L33-L85
[D-loader32]: https://github.com/nullmoth/daisy/blob/886245e9339aed815387677f688b4e1a5dc1ec1a/runtime/loader.c#L306-L410
[D-loader64]: https://github.com/nullmoth/daisy/blob/886245e9339aed815387677f688b4e1a5dc1ec1a/w64/loader.c#L117-L155
[D-lowheap]: https://github.com/nullmoth/daisy/blob/886245e9339aed815387677f688b4e1a5dc1ec1a/runtime/lowheap.c#L76-L118
[D-map]: https://github.com/nullmoth/daisy/blob/886245e9339aed815387677f688b4e1a5dc1ec1a/DAISY.md
[D-map64]: https://github.com/nullmoth/daisy/blob/886245e9339aed815387677f688b4e1a5dc1ec1a/w64/a64glue.c#L49-L59
[D-memory-issue]: https://github.com/nullmoth/daisy/issues/44
[D-net32]: https://github.com/nullmoth/daisy/blob/886245e9339aed815387677f688b4e1a5dc1ec1a/runtime/win_misc.c#L217-L275
[D-net64]: https://github.com/nullmoth/daisy/blob/886245e9339aed815387677f688b4e1a5dc1ec1a/w64/net.c
[D-package]: https://github.com/nullmoth/daisy/blob/886245e9339aed815387677f688b4e1a5dc1ec1a/app/convert.sh
[D-page-issue]: https://github.com/nullmoth/daisy/pull/35
[D-pipes64]: https://github.com/nullmoth/daisy/blob/886245e9339aed815387677f688b4e1a5dc1ec1a/w64/k32.c#L366-L429
[D-pointer]: https://github.com/nullmoth/daisy/blob/886245e9339aed815387677f688b4e1a5dc1ec1a/runtime/pe2.h#L11-L46
[D-process32]: https://github.com/nullmoth/daisy/blob/886245e9339aed815387677f688b4e1a5dc1ec1a/runtime/k32_core.c#L463-L464
[D-process64]: https://github.com/nullmoth/daisy/blob/886245e9339aed815387677f688b4e1a5dc1ec1a/w64/gap.c#L224
[D-readme]: https://github.com/nullmoth/daisy/blob/886245e9339aed815387677f688b4e1a5dc1ec1a/README.md
[D-rebase]: https://github.com/nullmoth/daisy/blob/886245e9339aed815387677f688b4e1a5dc1ec1a/pe2mac/lift_a64.py#L1868-L1936
[D-reg32]: https://github.com/nullmoth/daisy/blob/886245e9339aed815387677f688b4e1a5dc1ec1a/runtime/win_misc.c#L22-L93
[D-reg64]: https://github.com/nullmoth/daisy/blob/886245e9339aed815387677f688b4e1a5dc1ec1a/w64/k32.c#L190-L219
[D-release]: https://github.com/nullmoth/daisy/releases/tag/v1.2
[D-revision]: https://github.com/nullmoth/daisy/commit/886245e9339aed815387677f688b4e1a5dc1ec1a
[D-rewrite]: https://github.com/nullmoth/daisy/blob/886245e9339aed815387677f688b4e1a5dc1ec1a/pe2mac/rewrite.py#L460-L600
[D-run64]: https://github.com/nullmoth/daisy/blob/886245e9339aed815387677f688b4e1a5dc1ec1a/tools/run64.sh
[D-seh-issue]: https://github.com/nullmoth/daisy/issues/37
[D-seh64]: https://github.com/nullmoth/daisy/blob/886245e9339aed815387677f688b4e1a5dc1ec1a/w64/seh.c
[D-speed]: https://github.com/nullmoth/daisy/blob/886245e9339aed815387677f688b4e1a5dc1ec1a/tests/arm64/speed.py#L31-L90
[D-steam]: https://github.com/nullmoth/daisy/blob/886245e9339aed815387677f688b4e1a5dc1ec1a/w64/steamcore.h#L1-L95
[D-steam-build]: https://github.com/nullmoth/daisy/blob/886245e9339aed815387677f688b4e1a5dc1ec1a/tools/steam_sdk.py#L1-L85
[D-sync-state]: https://github.com/nullmoth/daisy/blob/886245e9339aed815387677f688b4e1a5dc1ec1a/pe2mac/lift_a64.py#L1499-L1507
[D-thread64]: https://github.com/nullmoth/daisy/blob/886245e9339aed815387677f688b4e1a5dc1ec1a/w64/k32.c
[D-unlifted]: https://github.com/nullmoth/daisy/blob/886245e9339aed815387677f688b4e1a5dc1ec1a/pe2mac/lift_a64.py#L2382-L2402
[D-unload32]: https://github.com/nullmoth/daisy/blob/886245e9339aed815387677f688b4e1a5dc1ec1a/runtime/loader.c#L577-L605
[D-unload64]: https://github.com/nullmoth/daisy/blob/886245e9339aed815387677f688b4e1a5dc1ec1a/w64/k32.c#L99-L106
[D-vm32]: https://github.com/nullmoth/daisy/blob/886245e9339aed815387677f688b4e1a5dc1ec1a/runtime/k32_core.c#L48-L156
[D-vm64]: https://github.com/nullmoth/daisy/blob/886245e9339aed815387677f688b4e1a5dc1ec1a/w64/natives.c#L21-L64
[D-wgl]: https://github.com/nullmoth/daisy/blob/886245e9339aed815387677f688b4e1a5dc1ec1a/w64/wgl.m#L7-L43
[D-window]: https://github.com/nullmoth/daisy/blob/886245e9339aed815387677f688b4e1a5dc1ec1a/runtime/arm64/glue.c#L43-L90
[F-arch]: https://github.com/RecastIR/forge/blob/9f19919e39b1c236339aaa8182a42477f34cd2a6/docs/research/guest-architecture-extensibility.md
[F-build]: https://github.com/RecastIR/forge/blob/9f19919e39b1c236339aaa8182a42477f34cd2a6/docs/building.md
[F-ci]: https://github.com/RecastIR/forge/blob/9f19919e39b1c236339aaa8182a42477f34cd2a6/.github/workflows/ci.yml
[F-comp1-head]: https://github.com/RecastIR/forge/commit/3f34de1c5f5ccb95122d5287f9825a8fcfa6b9e2
[F-conc]: https://github.com/RecastIR/forge/blob/9f19919e39b1c236339aaa8182a42477f34cd2a6/docs/research/concurrent-guest-execution-research.md
[F-cpu-classifier]: https://github.com/RecastIR/forge/blob/3f34de1c5f5ccb95122d5287f9825a8fcfa6b9e2/compiler/src/lift/lift.cpp#L509-L555
[F-cpu-context]: https://github.com/RecastIR/forge/blob/3f34de1c5f5ccb95122d5287f9825a8fcfa6b9e2/runtime/include/forge/process.h#L67-L84
[F-cpu-decoder]: https://github.com/RecastIR/forge/blob/3f34de1c5f5ccb95122d5287f9825a8fcfa6b9e2/compiler/src/lift/recovery.cpp#L1484-L1533
[F-cpu-forms]: https://github.com/RecastIR/forge/blob/3f34de1c5f5ccb95122d5287f9825a8fcfa6b9e2/compiler/src/lift/integer.cpp#L102-L147
[F-cpu-negative]: https://github.com/RecastIR/forge/blob/3f34de1c5f5ccb95122d5287f9825a8fcfa6b9e2/tests/integration/test_imports.py#L224-L245
[F-cpu-operands]: https://github.com/RecastIR/forge/blob/3f34de1c5f5ccb95122d5287f9825a8fcfa6b9e2/compiler/src/lift/operands.cpp#L17-L88
[F-design]: https://github.com/RecastIR/forge/blob/9f19919e39b1c236339aaa8182a42477f34cd2a6/docs/design-guide.md
[F-diagnostics]: https://github.com/RecastIR/forge/blob/9f19919e39b1c236339aaa8182a42477f34cd2a6/docs/diagnostics.md
[F-eager-admission]: https://github.com/RecastIR/forge/blob/3f34de1c5f5ccb95122d5287f9825a8fcfa6b9e2/compiler/src/lift/executable.cpp#L238-L289
[F-evidence]: https://github.com/RecastIR/forge/blob/9f19919e39b1c236339aaa8182a42477f34cd2a6/docs/research/evidence-revisions.md
[F-exec]: https://github.com/RecastIR/forge/blob/9f19919e39b1c236339aaa8182a42477f34cd2a6/docs/research/guest-execution-state-research.md
[F-executable-cpu-negative]: https://github.com/RecastIR/forge/blob/3f34de1c5f5ccb95122d5287f9825a8fcfa6b9e2/tests/integration/test_executable.py#L1793-L1828
[F-fault]: https://github.com/RecastIR/forge/blob/9f19919e39b1c236339aaa8182a42477f34cd2a6/docs/research/managed-fault-effect-qualification.md
[F-function-test]: https://github.com/RecastIR/forge/blob/9f19919e39b1c236339aaa8182a42477f34cd2a6/docs/testing.md#L241-L261
[F-license]: https://github.com/RecastIR/forge/blob/9f19919e39b1c236339aaa8182a42477f34cd2a6/LICENSE
[F-licensing]: https://github.com/RecastIR/forge/blob/9f19919e39b1c236339aaa8182a42477f34cd2a6/docs/licensing.md
[F-lifting]: https://github.com/RecastIR/forge/blob/9f19919e39b1c236339aaa8182a42477f34cd2a6/docs/lifting.md
[F-memory]: https://github.com/RecastIR/forge/blob/9f19919e39b1c236339aaa8182a42477f34cd2a6/docs/guest-memory-architecture.md
[F-memory-measurements]: https://github.com/RecastIR/forge/blob/9f19919e39b1c236339aaa8182a42477f34cd2a6/docs/research/backing-storage-measurements.md
[F-native-output]: https://github.com/RecastIR/forge/blob/9f19919e39b1c236339aaa8182a42477f34cd2a6/compiler/src/output/executable.cpp#L120-L138
[F-program]: https://github.com/RecastIR/forge/blob/9f19919e39b1c236339aaa8182a42477f34cd2a6/docs/program-architecture.md
[F-provider]: https://github.com/RecastIR/forge/blob/9f19919e39b1c236339aaa8182a42477f34cd2a6/docs/runtime-provider-architecture.md
[F-provider-pair]: https://github.com/RecastIR/forge/blob/9f19919e39b1c236339aaa8182a42477f34cd2a6/docs/research/multi-image-reference-qualification.md
[F-readme]: https://github.com/RecastIR/forge/blob/9f19919e39b1c236339aaa8182a42477f34cd2a6/README.md
[F-regression]: https://github.com/RecastIR/forge/blob/9f19919e39b1c236339aaa8182a42477f34cd2a6/tests/differential/README.md#L339-L368
[F-revision]: https://github.com/RecastIR/forge/commit/9f19919e39b1c236339aaa8182a42477f34cd2a6
[F-runtime]: https://github.com/RecastIR/forge/blob/9f19919e39b1c236339aaa8182a42477f34cd2a6/docs/runtime-architecture.md
[F-service-catalogue]: https://github.com/RecastIR/forge/blob/3f34de1c5f5ccb95122d5287f9825a8fcfa6b9e2/runtime/include/forge/service_signature.h#L538-L582
[F-service-values]: https://github.com/RecastIR/forge/blob/3f34de1c5f5ccb95122d5287f9825a8fcfa6b9e2/runtime/include/forge/service_signature.h#L59-L70
[F-testing]: https://github.com/RecastIR/forge/blob/9f19919e39b1c236339aaa8182a42477f34cd2a6/tests/differential/README.md
[P-fibers]: https://learn.microsoft.com/en-us/windows/win32/procthread/fibers
[P-fls]: https://learn.microsoft.com/en-us/windows/win32/api/winnt/nc-winnt-pfls_callback_function
[P-free]: https://learn.microsoft.com/en-us/windows/win32/api/memoryapi/nf-memoryapi-virtualfree
[P-intel-basic]: https://cdrdv2-public.intel.com/929351/253665-093-sdm-vol-1.pdf
[P-intel-strings]: https://cdrdv2-public.intel.com/929354/253667-093-sdm-vol-2b.pdf#page=275
[P-intel-xgetbv]: https://cdrdv2-public.intel.com/929356/334569-093-sdm-vol-2d.pdf#page=39
[P-iocp]: https://learn.microsoft.com/en-us/windows/win32/api/ioapiset/nf-ioapiset-postqueuedcompletionstatus
[P-llvm]: https://llvm.org/docs/Atomics.html
[P-musttail]: https://clang.llvm.org/docs/AttributeReference.html#musttail
[P-pages]: https://learn.microsoft.com/en-us/windows/desktop/Memory/page-state
[P-polyform]: https://polyformproject.org/licenses/noncommercial/1.0.0
[P-protect]: https://learn.microsoft.com/en-us/windows/win32/api/memoryapi/nf-memoryapi-virtualprotect
[P-windows-features]: https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-isprocessorfeaturepresent
[P-windows-native-system]: https://learn.microsoft.com/en-us/windows/win32/api/sysinfoapi/nf-sysinfoapi-getnativesysteminfo
[P-windows-thread-xstate]: https://learn.microsoft.com/en-us/windows/win32/api/winbase/nf-winbase-getthreadenabledxstatefeatures
[P-windows-x64-abi]: https://learn.microsoft.com/en-us/cpp/build/x64-calling-convention?view=msvc-180
[P-windows-xstate]: https://learn.microsoft.com/en-us/windows/win32/api/winbase/nf-winbase-getenabledxstatefeatures
[P-windows-xstate-context]: https://learn.microsoft.com/en-us/windows/win32/debug/working-with-xstate-context
