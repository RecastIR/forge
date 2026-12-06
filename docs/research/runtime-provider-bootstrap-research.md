# Runtime reuse, specialization and bootstrap architecture

Follow-up: [RTP.2a leaf qualification](runtime-leaf-qualification.md) compares the
selected string/FP algorithms with exact Windows contracts and the current Forge
memory/execution boundary. Its decisions and measurements are revision-specific;
this report remains the original architecture investigation.

**RTP.1 — investigation and proposed direction.** Audited `main`:
[`0f5c3459935a69b7bf609a48b7413ff116f83263`](https://github.com/RecastIR/forge/commit/0f5c3459935a69b7bf609a48b7413ff116f83263),
December 5, 2026. This includes MEM.1a, CONC.1, EXEC.1 and EXEC.2a. This
report adds research and disposable reproducers, not a provider API, new service,
execution mode, admission exception or compatibility claim.

Follow-up: [RTP.1a — component sourcing, licensing and custom providers](runtime-component-sourcing-research.md)
evaluates concrete ReactOS, musl and MinGW source closures. Its new measurements
and sourcing recommendations do not replace the historical evidence below.

[RTP.2b — stateful qualification](runtime-stateful-qualification.md) now records
the selected UCRT contract, ownership closure, narrow MinGW adaptation and
independent reference comparisons. The RTP.1 evidence below remains historical.

[RTP.3 — runtime provider architecture](../runtime-provider-architecture.md) is
the canonical specification that consumes these findings. The proposals below
keep their original status and are not amended by it.

## Executive summary

**Forge can make runtime preservation and reuse its architectural direction,
while continuing to own translation, execution infrastructure and Windows
compatibility. The evidence supports a qualified hybrid; it does not yet establish
that a complete reused CRT will run on Forge.** Choose implementations at coherent
state boundaries. Preserve original statically linked runtime code by default;
investigate original or purpose-built guest providers for stateful libraries;
reuse portable source algorithms or native host routines only behind explicit
semantic and memory contracts.

The useful unit is often an **instance of a stateful runtime component**, not an
import name. Allocation/deallocation, FILE/fd operations, errno, locale, exported
cells and termination callbacks have observable relationships. Moving only one
side to another CRT creates conflicting owners. Conversely, a validated byte
algorithm need not bring an entire CRT with it. Multiple original CRT instances
can legitimately coexist; coherence means preserving their separate domains,
not forcing the whole guest process to share one CRT. [Ownership](#provider-ownership-and-composition)

The current-source audit materially updates the old Wine inventory: **16 of its
153 ordinary imports now match native catalogue names, compared with eight in
the historical assessment**. The added matches are critical-section and dynamic
TLS operations. This is a name inventory, not provider qualification. Wine reads
guest-visible lock, TEB and PEB fields that these bounded adapters do not fully
supply. DLL lifting, cross-image identity, loader lifecycle and exceptions remain
separate gaps. MEM/CONC/EXEC improve the contracts for addressing them; their
planned mechanisms are not present implementation. [Audit](#current-source-audit)

The experiments build and inspect real Windows x64 inputs, compare selected
source algorithms on a Linux host, examine a stateful upstream component, and
compile an ABI/IR probe for Windows and Darwin. No new Windows reference run or
macOS ARM64 Forge execution was available in this environment. Native forwarding
measurements are Linux proxies, not Darwin qualification. The report keeps those
limits separate from the repository's historical Windows, Wine and ARM64
observations. [Experiments](#bounded-feasibility-experiments)

**Change the role of incremental CRT import implementation.** Retain the existing
qualified adapters and use narrowly scoped additions to qualify execution and
platform contracts or satisfy an actual input. Do not use “implement the next
missing CRT name” as the primary long-term runtime strategy. Broad stateful CRT
work should first compare preservation, a configured guest build and source reuse.
The investigation does not justify immediately deleting working adapters or
committing Forge to Wine, LLVM libc, musl or a Microsoft redistribution route.

**Keep the foundational sequence:** MEM.1b → MEM.2a → MEM.2b → MEM.3 → MEM.4.
Run bounded provider qualification alongside it. Specify a production provider
abstraction only after a real comparison demonstrates the required boundary.
Multi-image execution, general callbacks, threading and exception/context work
remain independently gated. Go exposes requirements beyond CRT services: runtime
internal calling conventions, movable stacks, GC metadata and Windows thread
context/preemption behavior. Rust exposes target-specific panic/unwind and
runtime initialization requirements. Neither should be implemented as a special
scheduler or collector inside Forge. [Roadmap](#roadmap-dependencies-and-contract-implications)

## Evidence, scope and reproducibility

| Label | Meaning |
| --- | --- |
| **Measured** | A command run for RTP.1, with retained textual results and a reproducer. Build/inspection success is not execution success. |
| **Current source** | Inspected Forge implementation at the audited SHA. Test source describes asserted coverage, not a test rerun. |
| **Historical** | A result already recorded by another investigation, with its original revision and environment. |
| **Upstream source / documented** | An implementation or contract at the revision or retrieval date in the source inventory. |
| **Derived** | An engineering conclusion from named evidence and assumptions. |
| **Proposed** | A recommendation requiring maintainer acceptance before it becomes an architectural contract. |
| **Unverified** | A hypothesis, unrun comparison or missing capability; no numerical cost or performance claim follows. |

The supporting records are [upstream inventory and prior art](runtime-provider-bootstrap/upstreams.md),
[language bootstrap evidence](runtime-provider-bootstrap/bootstrap.md), and
[experiments and commands](runtime-provider-bootstrap/experiments.md). Canonical
contracts remain in [program architecture](../program-architecture.md),
[runtime architecture](../runtime-architecture.md),
[guest memory architecture](../guest-memory-architecture.md),
[CONC.1](concurrent-guest-execution-research.md),
[EXEC.1](guest-execution-state-research.md) and
[EXEC.2a](managed-fault-effect-qualification.md). Relative source links below
identify unchanged production files in the audited tree.

Selected upstream revisions are investigation inputs, not a claim to audit every
latest release. The producer compiler used for the experiments is separately
identified from Forge's required LLVM 23.1.5. A provider compiled with another
LLVM release does not qualify Forge's optimizer or backend.

## Current-source audit

### What Forge already represents

| Area | Current source and boundary | Implication for reuse |
| --- | --- | --- |
| PE/dependency inspection | [`pe/dependencies.h`](../../compiler/src/pe/dependencies.h) and [`dependencies.cpp`](../../compiler/src/pe/dependencies.cpp) return detached modules, locations and dependency edges. Parsing observes imports, exports, relocations, TLS and exception records. | Useful inventory inputs. This is not a live Windows loader or executable cross-image binding. |
| Recovery | [`recovery.cpp`](../../compiler/src/lift/recovery.cpp) owns recovered call groups and rejects DLL lifting with `ENTRY_DLL` in `validateEntry`. A group borrows one analyzed image. | An extra DLL cannot be added by independently lifting its exports and linking the native objects: that would omit common image/state ownership. |
| Address provenance | [`address_fact.h`](../../compiler/src/lift/address_fact.h), [`group_analysis.cpp`](../../compiler/src/lift/group_analysis.cpp) and [`image_memory.cpp`](../../compiler/src/lift/image_memory.cpp) distinguish stack/frame, image and process-storage facts and select checked backing. | Preserve these facts when adding providers. An upstream C pointer is not an already-authorized native pointer to guest storage. |
| Binding catalogue | [`service_signature.h`](../../runtime/include/forge/service_signature.h) declares DLL/export identity, arguments, pointer directions/extents, result/error policy, process requirements and control behavior. Current textual inventory finds 43 function bindings: 22 KERNEL32 and 21 MSVCRT. | Extend this authority for actual native adapters. Do not create a second signature catalogue in provider metadata. There is no qualified UCRT/API-set or general library-version resolution here. |
| Exported CRT data | [`crtDataExport`](../../compiler/src/lift/executable.cpp) recognizes four legacy MSVCRT cells: `_acmdln`, `__initenv`, `_fmode`, `_commode`. | These are real guest-visible storage obligations. General provider data exports need identity, relocation, mutation and ownership, not function wrappers. |
| Import admission | `validateEagerImports` in [`executable.cpp`](../../compiler/src/lift/executable.cpp) checks every ordinary eager import; delayed/bound/empty descriptors are rejected. Reachable language handlers prevent publication. | A trace showing an import was unused does not waive admission. Provider reduction must change a declared provider build or prove a future transformation, not suppress this gate. |
| Process/state | [`process_state.h`](../../runtime/src/compat/process_state.h) places one bounded native CRT's parameters, streams, errno, heap accounting, math handler and termination registry in the managed Windows occurrence. [`instance.h`](../../runtime/src/core/instance.h) owns checked reservations and heap backing. | Adequate for the current single-CRT subset. It is not a general model for several CRT instances or per-thread CRT state. Do not prematurely split it without the first multi-owner consumer. |
| Memory | [`guest_memory.cpp`](../../runtime/src/core/guest_memory.cpp) preflights checked transfers; the scalar resolver lends a pointer for the current instruction. General reserve/commit/decommit and scoped provider borrows are still MEM work. | Reused routines must use this authority, or a later qualified borrow over the same authority. A second provider address map is unacceptable. |
| Calls/callbacks | Shared generated execution context, protected return slots and bounded initializer/termination dispatch exist. Native-to-guest callbacks borrow the current invocation and execute outside the instance lock. | A useful starting point, not arbitrary signatures, returned function pointers, foreign-thread delivery or cross-image callbacks. |
| Threads/TLS | Core thread identity and last error exist. Dynamic TLS supports the managed primary thread. Critical sections support same-owner recursion and reject foreign-owner contention. | Not guest thread creation, contended synchronization, complete TEB memory, PE static TLS or loader callbacks. |
| Execution state | EXEC.1 audits persistent GPR storage plus compiler-held flags/native activations; there is no complete architectural context, general RIP, SIMD/FP state or resumable fault record. | IR providers and host adapters must obey actual transition contracts, not assume an emulator-style complete CPU context. |

The catalogue count and Wine name intersection are reproduced by
[`audit_catalogue.py`](runtime-provider-bootstrap/audit_catalogue.py). The script
counts declarations actually listed in `services`, and joins only ordinary
`direct` rows of the checked-in Wine inventory. It does not infer semantic support
from an equal name.

### Reconcile the deferred Wine provider

The [historical Wine 8 feasibility report](../crt-provider-feasibility.md) studies
Debian `wine 8.0~repack-4`, not simply the upstream Wine 8 tag. It records a
3,555,311-byte DLL, 153 ordinary imports and 1,185 occupied named ordinals. Its
binary, applied Debian source patches and hashes remain the authority for that
experiment. RTP.1 does not rebuild that binary or present those measurements as
new results.

**Measured source inventory:** the current catalogue matches 16 ordinary provider
imports; 137 remain unmatched. The eight additional names are the four
critical-section functions and `TlsAlloc/Free/GetValue/SetValue`. `VirtualQuery`
is a current Forge binding but is not one of this DLL's 153 ordinary imports.
Name matching is a necessary discovery step, not an ABI, initialization or
semantics verdict.

| Previous blocker | Current assessment | Foundation or implementation-specific consequence |
| --- | --- | --- |
| Private heap/process heap and allocations | General Windows heap identity is still missing; the native CRT currently allocates through core with its own bounded accounting. | MEM.2 supplies allocation/backing mechanisms. Windows heap handles and provider allocation policy remain different owners. Wine's exact two-heap arrangement is implementation-specific, but stateful allocator ownership is general. |
| Dynamic TLS | The four APIs now exist for one managed thread. | This removes missing names, not direct TEB coherence, static TLS, thread attach/detach or provider thread-state initialization. CONC and loader work remain. |
| Critical sections | Four APIs exist, with opaque guest bytes and a host-side semantic registry. Wine reads `DebugInfo` and writes through it during its lock initialization. | This particular source path still needs a qualified guest layout or an upstream adaptation that preserves the selected profile. A zero/opaque field is not a valid `DebugInfo` object. |
| TEB/PEB reads | Only selected NT_TIB fields are backed today; last error is a core cell and dynamic TLS values use primary-thread storage. | MEM prevents duplicate backing; Win32 must supply coherent guest layouts. It must not introduce a second authoritative last-error/TLS/heap identity behind direct reads. |
| MSVCRT exported data and FILEs | Native legacy cells and stream objects exist for the supported subset. | A guest provider must own its own data and stream implementation as a coherent component. Passing its FILE to the current native stream adapter would mix layouts and owners. |
| EXE/DLL/EXE round trips | Same-image bounded callbacks exist; DLL lifting and multi-image execution do not. | Multi-image identities, relocation/binding, stable callable guest addresses and common execution ownership remain newly specified follow-up work. |
| Attach/detach and module pinning | Managed one-image lifecycle exists; Windows loader lifecycle and `LdrAddRefDll` do not. | Wine's attach-time pin is specific; ordered initialization, rollback and unload safety are general. |
| Exceptions, nonlocal transfer, FP/SIMD | EXEC.2a qualifies particular terminal fault effects. It adds no production execution mechanism. | Full Windows context/dispatch, native-frame abandonment and FP state are still future consumers. Source reuse does not eliminate them if the reused component exposes them. |
| GUI, crypto and conditional lookup | Historical provider has code-backed delay paths to USER32/ADVAPI32 and conditional CLR lookup. | A purpose-built profile may exclude unsupported exports/subsystems with explicit rejection. They cannot be removed merely because the `argc` trace missed them. |
| Windows semantic differences | Historical exit-registration and stdio/argument probes distinguish Wine from Windows. | Translating Wine preserves Wine's behavior. Qualification must identify and accept, correct or reject those differences explicitly. |

### What the recent foundations change

The merged memory specification establishes the direction of one process-owned
address space, distinct guest page state/backing and scoped authority. CONC.1
identifies shared-access, thread/carrier and revocation obligations. EXEC.1
separates memory quiescence from state capture and continuation authority.
Together these remove ambiguity in how a future provider should integrate.
They do **not** remove the implementation work or establish its cost.

EXEC.2a's historical baseline/O2 observations show earlier stores surviving a
later fault, later effects being suppressed, and specific REP STOSQ progress.
Its immediate recommendation is static access-site attribution through a
versioned diagnostic query. It does not justify exposing a full register context,
restarting a faulting operation or adding a language exception engine to MEM.2b.
[EXEC.2a limits](managed-fault-effect-qualification.md#limits)

The current startup documentation's latest matrix remains **0/16 completed native
startup comparisons**: fifteen inputs stop at the unrecorded `___chkstk_ms`
stack probe; Release `argv_edges` stops at an unsupported MOVQ prefix. These are
historical preserved results, not fresh executions. Fixing them alone would not
satisfy static TLS, eager imports and exception publication.
[Latest matrix](../../tests/differential/fixtures/startup/README.md#persistent-destructor-cursor)

## Responsibility classification

**Proposed:** classify by the state and machine effects a component owns, not by
its source language or whether it directly imports an OS function.

| Responsibility | Execution infrastructure | Windows compatibility | Language/library owner and overlap |
| --- | --- | --- | --- |
| Addressing and memory | Guest VA, access semantics, backing lifetime, bounds, faults and checked/proven access routes. | Windows allocation granularity, page operations, heap handles and errors. | CRT/GC allocation policy, arenas, object bookkeeping. Core owns backing; policy does not gain a second address authority. |
| Thread execution | Guest thread/invocation identity, execution carrier, stacks, transitions and admission. | Thread IDs, creation/exit, TEB, synchronization, waits and OS callbacks. | CRT per-thread data; Go goroutines and scheduler. A goroutine is not a Windows thread; host TLS is not automatically either. |
| Stack/control | Guest stack identity, return protection, instruction effects, admitted destinations and native continuation relationship. | Windows stack reserve/commit/guard policy and exception context APIs. | Stack-probe code, split/movable stacks, language cleanup and panic policy. Preserve compiler-generated helpers where supported. |
| Faults and exceptions | Attribute machine events, capture a qualified context when needed, abandon/restore execution safely. | Windows SEH dispatch, function-table lookup, handler ordering and unwind mechanisms. | C++ personalities/RTTI/cleanup; Rust panic payloads/hooks; Go panic/defer/recover. Core supplies mechanisms without interpreting language objects. |
| Loader/bootstrap | Own mapped occurrences and admitted code/data identity. | Module resolution, API sets/forwarders, static TLS, attach/detach, loader ordering and rollback. | CRT entry, constructors, arguments, locale, streams and exit registration. Original startup remains executable code; Forge's native launcher remains only its host. |
| Bytes and numbers | Checked accesses and relevant machine/FP state. | Windows codepage/NLS contracts where required. | String/memory/math algorithms; formatting, parsing, locale and errno. A math function may invoke a callback or affect FP/error state even without a direct OS call. |
| Files/console | Access and retained-buffer lifetimes. | HANDLE semantics, file position, console behavior and Windows errors. | FILE/fd tables, buffering, text translation and formatting. A host descriptor is a backend resource, not a guest FILE. |
| Arguments/environment | Back guest-visible bytes and references. | Canonical process command line and environment inputs, Windows encoding. | Per-CRT parsing, wildcard policy, mutable argv/env snapshots and exported cells. Distinct snapshots may be legitimate; accidental duplicate authority is not. |
| Termination | Propagate terminal outcomes, retire execution/borrows/backing in order. | Thread/process termination and loader detach. | Exit tables, destructors, quick/normal/abnormal exit and runtime cleanup. `_cexit`, CRT `exit` and `ExitProcess` are different operations. |

Small coherent ownership boundaries are determined by **observable closure**:
collect the operations and directly accessible data that can read or mutate the
same invariant. For example, replacing `malloc` while preserving the old
`realloc`, aligned free, usable-size query or exception allocation is incomplete.
A stateless helper is separable only after accounting for hidden globals, errno,
locale, FP control, callbacks, over-reads and fault ordering. Source visibility
makes that analysis easier; it does not itself prove separability.

## Upstream implementations and prior art

The [pinned inventory](runtime-provider-bootstrap/upstreams.md) records the exact
revisions, relevant source paths and licensing evidence for LLVM libc,
compiler-rt, Wine, MinGW-w64, ReactOS, musl, Cosmopolitan, Hangover, FEX, Box64,
Box86 and QEMU. It distinguishes Forge's LLVM baseline, selected experimental
releases and the Debian-patched historical Wine provider.

The transferable results are architectural patterns, not compatibility proofs:

| System | Transferable technique | Boundary that prevents direct adoption |
| --- | --- | --- |
| Wine | Windows-shaped library interfaces and data, per-module initialization, platform abstraction and extensive behavioral tests. | Its loader, TEB, server/Unix support and runtime implementation form an environment. Taking a source file or PE alone does not take that environment, and Wine behavior is not the Windows oracle. |
| Hangover | Deliberate separation between emulated application execution and native Wine platform services; explicit transition boundaries. | It relies on Wine and dynamic execution machinery. Forge must recover and admit targets ahead of time and retain its own guest memory model. |
| FEX | Generated typed thunks, explicit argument packing/unpacking, host/guest wrapper pairs and callback conversion. | Linux library ABIs, address-space assumptions and dynamic discovery differ from Windows-to-Darwin AOT. Generated wrappers still require manually defined semantic contracts. |
| Box64/Box86 | Per-library wrapper inventories, special handling for variadics, callback trampolines and data symbols. | This demonstrates the maintenance burden as well as the opportunity. Wrapper lists do not prove Windows layout, error or state equivalence; interpreter/dynarec fallbacks are unavailable to Forge. |
| QEMU user mode | Preserve guest userspace libraries while translating machine execution and adapting the syscall/platform boundary; explicit signal/context restoration machinery. | Its Linux/BSD ABI coverage, runtime code discovery and full CPU state are different foundations. Forge can transfer the layering, not assume QEMU's mechanisms already exist. |
| LLVM libc overlay | Select a bounded set of libc implementations while relying on a surrounding libc for the rest. Its documented exclusion of FILE-dependent functions makes the state boundary explicit. | Overlay assumes a common host ABI/environment. It does not make a guest Windows FILE compatible with Darwin, or solve guest pointers. |
| compiler-rt/LLVM runtimes | Separate builtins, unwind, language ABI and library components; target-specific implementations can be selected at build time. | Builtins can encode x86/Windows FP, stack or exception assumptions. libc++/libc++abi/libunwind are not arbitrary MSVC STL/VCRuntime replacements. |
| musl | Small inspectable algorithms and clear internal seams in some components. | Its process, TLS, syscall, locale and stdio contracts are its own libc, principally for Linux. Reusing an algorithm is different from substituting the runtime. |
| MinGW-w64 | Windows startup objects, CRT-family selection, support routines, import libraries and configurable build composition. | It usually expects MSVCRT/UCRT underneath; it is not a standalone complete replacement for those DLLs. |
| ReactOS | Windows-oriented CRT/NT implementations and source for investigating guest layouts and OS/runtime seams. | File-level licensing and dependencies vary, and its environment/architecture coverage must be audited. Its existence is not an x64 provider qualification. |
| Cosmopolitan | Source-level platform abstraction, build-time specialization and an explicit application/runtime composition. | Applications are built for its ABI/loader conventions. It is not a drop-in runtime for arbitrary existing Windows binaries. |

No project above establishes that native wrapping, guest translation or source
reuse wins on Forge's performance or maintenance costs. Their relevant lesson is
to keep the boundary explicit and qualify the actual combination.

## Language bootstrap comparison

The [bootstrap record](runtime-provider-bootstrap/bootstrap.md) follows actual
toolchain source and documents what was compiled versus only inspected. It
covers MinGW legacy MSVCRT and UCRT, MSVC UCRT/VCRuntime, MinGW C++, MSVC C++,
LLVM runtimes, Rust Windows MSVC/GNU and Go. It includes new C, C++ and Go PE
inventories with unmodified normal entry paths; no fixture calls `main` directly
to bypass startup.

| Family | Composition and startup requirements | Preferred preservation/reuse direction |
| --- | --- | --- |
| MinGW C | Startup objects in the EXE; legacy MSVCRT or UCRT imports; initialization tables, arguments, pseudo-relocation, static/dynamic TLS and destructor machinery. Empty pseudo-relocations in one producer do not remove the feature generally. | Preserve startup and compiler helpers. Compare a coherent imported CRT provider with the qualified native subset. Treat MSVCRT and UCRT as separate contracts. |
| MSVC C | Security initialization and CRT entry cooperate with VCRuntime/UCRT; `/MD` and `/MT` change library/state placement; initialization and termination are not just an argv adapter. | Preserve original startup and selected toolset family. Qualify source/documented assumptions against exact toolset binaries before substituting stateful pieces. |
| MinGW C++ | C startup plus compiler support, libgcc/libstdc++ and possibly winpthreads, depending on compiler/thread/exception configuration. RTTI, static guards, throwing paths and thread-local destruction add roots. | Preserve the selected family together. A libstdc++ object or exception cannot be routed to a libc++/MSVC component based on similar function purpose. |
| MSVC C++ | UCRT and VCRuntime plus STL ABI; RTTI, exception metadata, static initialization guards and thread-local cleanup. | Guest preservation is the fidelity baseline. Native STL substitution has substantially more ABI obligations than a C leaf routine. |
| Clang/LLVM | Target/configuration selects UCRT or another C runtime, compiler-rt or libgcc, libc++ or libstdc++, and a compatible exception/unwind implementation. Clang targeting MSVC is a different composition from LLVM-MinGW. | Source-reuse individual proven builtins; preserve a matched guest C++ runtime stack. Do not infer runtime family from the compiler name. |
| Rust | `lang_start`/standard-library initialization, Windows process inputs, allocation, TLS and panic behavior; MSVC/GNU targets choose different link and unwind support. `panic=abort` is a producer/profile choice, not a legal rewrite of an existing unwind binary. | Preserve statically linked Rust standard library/runtime. Provide Windows and execution contracts underneath; do not reimplement Rust panic payloads or allocator policy in core. |
| Go | Embedded runtime, `rt0` entry, g/m setup, runtime initialization, package init, scheduler, GC, stack growth/copying and goroutine transitions; Windows threading, VM, event/I/O and exception/context APIs. | Preserve the runtime. Advance explicit internal-ABI, stack/context, metadata and concurrency capabilities before claiming support. Replacing a CRT cannot solve these requirements. |

**Derived:** language-agnostic does not mean all internal calls follow the public
Win64 C ABI. Go's ABIInternal/ABI0 and hand-written runtime assembly are concrete
counterexamples. Preserve today's verified calling assumptions for current
inputs; a future execution profile must explicitly qualify another convention,
stack transfer and continuation model. Do not guess a language from symbols and
silently disable nonvolatile/return safety checks.

Go also prevents equating cooperative memory quiescence with application runtime
support: its Windows runtime uses thread-context/preemption mechanisms and
retains guest code/stack metadata. A correct translation must keep metadata
interpretable in the guest coordinate system and expose the state required by
the runtime at its qualified transitions. Native ARM unwind data or a host PC
alone is insufficient. Rust's unwind mode tests the same separation between
machine control transfer, Windows dispatch and language-owned cleanup. These are
later consumers of EXEC, not reasons to put a Go scheduler or Rust panic engine
in MEM.2.

## Alternative architecture assessment

Each strategy below is evaluated independently. The preferred composition is in
[the recommendation](#recommended-architectural-direction); no strategy is a
fallback that bypasses admission.

### A. Native host library forwarding

**Feasible candidate:** scalar or byte operations with a fixed signature, bounded
valid memory, no retained pointers/callbacks, and qualified result/error/FP
semantics. A wrapper decodes the guest ABI, validates or stages memory, invokes
the host operation and publishes the guest result. It must translate any returned
interior pointer back to the corresponding guest VA, preserve aliasing where
observable, and define zero-length, overflow and failure behavior.

**Not qualified as general forwarding:** Darwin `printf`/`vfprintf`, FILE/fd
operations, `malloc`/`free` returning host storage, locale, errno, wide strings,
unwind, or arbitrary callbacks. Windows LLP64 and Darwin LP64 differ; `wchar_t`
differs; variadic storage/calling rules and aggregate layouts differ. The measured
ABI probe also finds different `long double` sizes between GNU and MSVC Windows
targets despite equal LLVM target data-layout strings. [ABI probe](runtime-provider-bootstrap/experiments.md#abi-and-ir-probe)

A `va_list` is not a portable list of typed values. Equal pointer-sized
representations do not make guest slots consumable by a host variadic routine.
Formatting needs a qualified guest parser/argument decoder and coherent locale,
stream and error ownership. Math additionally needs return-bit, signed-zero,
NaN, rounding, exception-flag, errno and legacy `_matherr` assessment; ordinary
numerical agreement does not establish the whole contract.

For memory, validating one address is insufficient. A native vectorized string
routine may read ahead; a host fault cannot automatically be converted into a
precise guest fault. A scoped contiguous borrow must cover every permitted access
and survive no callback/mapping mutation. Copying inputs can be appropriate for
a declared interface, but cannot silently change aliasing, partially committed
effects or pointer identity. With concurrent guests, host non-atomic memory
operations must also satisfy CONC's shared-event contract. **Verdict:** qualify
narrow leaves; do not select a generic libc bridge. [Apple ABI and source references](runtime-provider-bootstrap/upstreams.md)

### B. Source-level runtime reuse

Source reuse offers two very different products. **Algorithm reuse** compiles a
selected implementation with a Forge-owned wrapper and Windows-width interface.
**Runtime substitution** adopts the upstream's state, initialization, TLS,
allocation and platform behavior. The former is often tractable; evidence for it
does not establish the latter.

LLVM libc and musl provide candidate memory/string/math algorithms. compiler-rt
provides individual arithmetic builtins, but target-specific builtins, stack
probes, atomics and exception support need separate analysis. Wine/ReactOS provide
Windows-shaped behavior with larger state/platform dependencies. MinGW-w64
provides startup and compatibility/support components, often importing the CRT
itself. Cosmopolitan provides a deliberately integrated alternative environment,
not a Windows CRT substitute. [Pinned paths and build seams](runtime-provider-bootstrap/upstreams.md)

Compile independent components with their original notices and generated inputs.
Prefer upstream configuration and wrappers over edits. Reuse exact fixed-width
layouts or explicit marshalling; do not make a host compiler's `long`, native
pointer or TLS variable authoritative guest storage. For stateful code, route
process/thread access through the actual owner and retain guest callback VAs.
Generated adapters can produce mundane packing code and validate declared
layouts. They cannot infer error, alias, lifetime or nonlocal-transfer semantics.

Build-system friction matters: LLVM's per-entrypoint dependency graph, a libc's
private headers, Wine's generated headers/export specs and MinGW's configure
choices are part of the provenance. Copying a function into a standalone file may
make one build pass while losing upstream fixes and its intended environment.
**Verdict:** qualify source algorithms and a small stateful seam first; select a
whole native source-derived provider only after its guest data/state model is
demonstrated. Maintenance is unmeasured until refreshes and semantic regressions
have actually been run.

### C. Specialized guest runtime providers

Build a Windows x64 PE DLL or static archive from selected upstream components,
with a deliberately bounded public surface. This keeps guest pointer width,
record layout and machine ABI in the input binary and permits normal Forge
memory/control instrumentation. A static archive is consumed by a real Windows
link before Forge sees the PE; Forge does not currently ingest arbitrary archive
members as a new source format.

Use source/component selection, platform shims, explicit export lists, function
sections and link elimination. Retain debug information, a link map, source
digests and a component manifest as recovery aids. A source manifest supplies
evidence about roots and ABI; it does not make unresolved indirect targets safe.
Cross-image optimization is later work after one coherent binding graph exists.

A narrowly declared provider can avoid dependencies that the full Wine MSVCRT
brings through unrelated exports, GUI diagnostics, random generation or optional
configuration. It cannot drop its own required initialization, allocator failure
path, data exports or thread cleanup and still claim the same runtime. A
byte-algorithm DLL with no heap/TLS/FILE semantics is a useful component provider,
not a reduced general MSVCRT. The experiments preserve that distinction.

Replacing platform calls with a small Forge-specific guest ABI could reduce
dependencies further, but every such interface becomes a maintained adapter and
qualification obligation. Prefer existing Windows interfaces where their semantics
are needed anyway. **Verdict:** promising comparative track; current DLL admission
is a concrete implementation blocker even for a zero-import DLL. No evidence
yet selects Wine as the source or establishes a full-CRT reduction percentage.

### D. Original runtime preservation

Preserving statically linked code is the natural binary-translator baseline:
do not discard an embedded allocator, Rust standard library or Go runtime just
because its function is recognizable. Imported application-local or redistributable
DLLs require a multi-image AOT graph with per-occurrence data, relocations,
function/data export resolution, forwarders/API-set policy and stable guest
function identity. The original application entry and loader roots remain roots.

Initialization must order dependency attachment, TLS and constructors, including
cycles/rollback, thread events and detach. Dynamic lookup must produce an admitted
guest identity or an explicit unsupported result under the selected profile.
Known finite lookup sets may be prepared ahead of time; arbitrary new code,
runtime-generated executable callbacks and unforeseen modules have no dynamic
emulator fallback. Preserve original exception/TLS metadata and admit the
associated handlers and transitions before publication.

This strategy has the strongest starting point for implementation-specific ABI
and state fidelity, but unsupported instructions, assembly conventions, changing
code and native-frame assumptions still apply. An original library may contain
machine behavior outside the source language's defined subset; source-level UB
assumptions cannot silently erase it from a binary preservation contract.

Redistribution is a separate question. User possession of a DLL, a permissive
application license or permission to redistribute an **unmodified** redistributable
does not automatically authorize distributing a translated/combined artifact.
Local use, bundling originals and distributing derived native outputs need
separate rights assessments. **Verdict:** default for embedded code and long-term
fidelity reference for imported providers; technical and distribution feasibility
must be independently qualified.

### E. Guest-aware LLVM IR providers

LLVM IR could retain source-level function/type/root information and avoid some
binary recovery. It is not a portable serialization of a Windows runtime. The
frontend already fixes integer widths, record layout, variadic lowering,
calling-convention constructs and target intrinsics. Optimization adds assumptions
such as `inbounds`, alignment, alias/lifetime facts, `nounwind`, `nosync`, and
memory-effect summaries. Simply changing triple/data layout does not rewrite
those semantics. [Measured IR](runtime-provider-bootstrap/experiments.md#abi-and-ir-probe)

A viable experiment needs an explicit transformation boundary before assumptions
become invalid: distinguish guest memory from provider-private host temporaries;
lower guest loads/stores/bulk operations to Forge's authoritative access routes;
represent guest function pointers as guest identities; transform globals/TLS and
relocations; dispatch callbacks through admitted targets; and preserve tagged
terminal/fault outcomes across provider calls. Address spaces alone do not
provide these rules. One emitted module has one native data layout; guest record
offsets must be represented explicitly where the two layouts differ.

Audit atomics, volatile access, inline assembly, x86 intrinsics, `va_*`, SEH
funclets/personality calls, `setjmp`/`longjmp`, escaped stack addresses, and C/C++
undefined behavior. Injecting checked helpers after optimizations that assumed
valid native pointers may be too late. Helper attributes must allow actual
faults, callbacks and memory mutation; cross-module LTO cannot restore a semantic
contract already lost at the frontend boundary.

The likely advantage is reduced recovery burden and specialization with explicit
source roots. The likely cost is maintaining a new semantic lowering and its
interaction with each LLVM revision. Neither performance nor net maintenance
advantage is measured. **Verdict:** bounded later experiment against the same
component built as a PE; no production path or simple-retargeting proposal.

### F. Compiler-assisted runtime substitution

Imported symbol identity is a useful selection key when combined with the
resolved library/version/profile and an explicit binding contract. Static code
requires stronger evidence: input digest, exact code/data identity, relocation
and build provenance, known signature, proved preconditions and observable
effects. Debug names, library fingerprints and semantic recognition may nominate
candidates, but are not sufficient equivalence proofs.

A qualification record must cover return bits, memory effects/order, overlap,
faults, error/TLS/FP state, callbacks, termination and address identity, plus
negative tests for nearby non-equivalent variants. A known source hash identifies
an implementation, not all its valid callers. Differential testing is evidence
within its corpus, not a universal equivalence proof. If preconditions or identity
cannot be established, preserve the original body when supported or report the
unsupported case.

LLVM intrinsics such as `memcpy`/`sqrt` can be emission choices only after proving
their permitted alignment, overlap, FP and failure semantics. Whole-program
specialization must record its assumptions and retain the original input for
verification. Existing recovered-group provenance and transformation contracts
are the starting point. **Verdict:** useful optimization after qualification;
not heuristic startup repair or a means to bypass an unsupported original path.

### G. Hybrid provider composition

**Proposed preferred direction:** combine D for original/embedded code, C for
qualified Windows-ABI components, B for reusable source algorithms, and A/F for
qualified leaves. E remains an experiment. The selection granularity depends on
observability: functions for truly separable leaves; coherent stateful components
for heaps/streams/termination; entire runtime families where internal objects and
exception ABI couple them; application profiles for the admitted composition.

Each guest-visible export resolves to one identity in one runtime instance.
Several implementation mechanisms may support it internally, but callers cannot
accidentally obtain different authoritative data or cleanup owners. Direct calls
inside preserved code must participate in the same state contract as imported
calls. Provider interposition cannot override a direct internal allocator or
termination path merely by replacing its public import.

Qualified interfaces may transfer values or copy data across domains. Sharing
objects requires a documented compatible ABI and owner; sharing a FILE pointer,
allocator block, exception object or locale handle by coincidence is rejected.
Reentry binds to the same guest thread and runtime instance, with fresh memory
authority after callbacks. A process-wide native singleton is not a shortcut for
per-instance state. **Verdict:** justified architectural target, with a manifest
and comparison corpus before any production framework.

## Dependency elimination and specialization

### Three different places to remove work

| Level | Useful mechanisms | Proof and maintenance boundary |
| --- | --- | --- |
| Source/build | Select translation units and generated tables; upstream configuration; explicit platform abstraction; exclude named optional subsystems. | A compatibility profile states permitted exports, inputs and lifecycle. Build a different declared provider rather than claiming a modified implementation is the original unrestricted one. Preserve notices and patch/configuration inputs. |
| Link | Archive extraction, function/data sections, COMDAT selection, LTO, visibility and symbol internalization. | Keep exports and address-taken/lifecycle/metadata roots. Verify the resulting PE and link map. A source function removed by LTO is not proof that all imports disappeared, or that DLL initialization became unnecessary. |
| Forge | Multi-image reachability, constant propagation, immutable-table proofs, cross-module specialization and dead data/code elimination. | Requires an admitted closed graph with stable code/data identities. Existing single-image branch/table proofs are useful, not a general whole-runtime reachability engine. Unknown dynamic roots conservatively retain dependencies or block the selected profile. |

Source knowledge can materially reduce recovery work: generate a finite export
list, retain symbols/unwind information, enumerate callback tables, eliminate
optional source units before instruction recovery, and record exact build
configuration. It does not prove behavior outside that configuration or authorize
erasing loader semantics from an original application. A provider rebuilt from
source is a new artifact with its own compatibility evidence.

### Required root accounting

| Root or relationship | Required treatment |
| --- | --- |
| Application entry, DLL entry, constructors/finalizers | Keep them and their declared invocation reasons/order, including failed attach rollback and normal/abnormal exit. Do not replace startup with a direct application call. |
| TLS directory, template, index and callbacks | Preserve template/index writes and per-thread lifetime, even if no ordinary code references a callback. Dynamic TLS allocation is a separate dependency. |
| Function/data exports and aliases | Public entry/data references are roots for the selected profile. Removing an export narrows the profile; preserve forwarded identities and alias/address-equality behavior where required. |
| Address-taken functions and tables | Prove the finite target set and writes to the table. Keep registration producers and consumers. A null value in one run is not an immutable null proof. |
| Dynamic module/symbol lookup | Resolve a proved finite universe with defined failure behavior, retain the required universe, or reject the profile. A constant-null implementation is not generic compatibility. |
| Exception/unwind metadata | Treat handler/personality/cleanup targets and function-table registration as roots. `.pdata` is evidence of ranges, not the complete graph. A no-throw trace does not eliminate unwind. |
| External callbacks and retained registrations | Keep every admitted delivery target through its lifetime, including error, cancellation, thread-exit and process-exit paths. Account for callback-created registrations. |
| Failure/diagnostic paths | Preserve allocation failure, invalid-parameter hooks, locale/encoding failure, math errors and termination effects, or explicitly exclude inputs before execution. |
| COMDAT/identical-code folding | Observe linker-selected identity and metadata. Do not newly merge address-distinct guest functions or data solely because emitted native bodies match. |
| Mutable exported cells | Include reads/writes/aliases and directly embedded addresses. Initializing a mirror once cannot replace authoritative storage. |

Maintain four distinct sets: **observed in a run**, **required by profile**,
**proved reachable from the admitted roots**, and **not proved removable**.
Only the first is a trace measurement. Reachability analysis may over-approximate;
unknown indirect targets must not be represented as an empty reachable set.

The old Wine `argc` relay is a lower bound on executed services. It neither
permits removing the other eager imports nor measures a retained-code percentage.
The experiment's full-versus-reduced **component** builds answer a smaller
question: whether source selection and link roots reduce a declared provider
without assuming reachability from one application trace.

## Provider ownership and composition

### Is an abstraction justified?

**Derived: yes, as a design subject; not yet as a production framework.** The
current catalogue describes native call boundaries, while inspection describes
static DLL dependencies and the managed occurrence owns one native CRT subset.
None describes a reusable component's state domain, source provenance,
initialization obligations and qualification. Those are concrete gaps exposed
by guest providers and multiple CRT instances.

Start with a research manifest referencing existing authorities. It should
eventually describe the following without duplicating signatures or address maps:

| Metadata | Owner/reference and purpose |
| --- | --- |
| Artifact/library identity, aliases, ABI/runtime version | Input digests, observed import/export metadata and an explicit resolution policy. Alias approval is version/profile-specific, not lowercased-name equivalence. |
| Function and data exports | Reference the canonical binding or admitted guest image/RVA/data identity. Record forwarding and address identity. |
| Required platform capabilities and providers | Semantic capabilities with versions/profiles, not merely a list of names. Include direct TEB/PEB access and failure/callback needs. |
| Initialization and termination | Ordered roots, attach reasons, rollback, thread events, reentrancy and unload constraints. Derive execution from one loader/lifecycle plan. |
| Process/thread/runtime-instance state | Explicit lifetime and authority for guest bytes and native-private state. Bind per-thread state to guest identity, not arbitrary host TLS. |
| Memory and callbacks | Allocation/free families, borrow/retain/mutate behavior, pointer representation, callback signatures/targets and terminal/nonlocal effects. Extend existing service summaries only for a consumer. |
| Profile and qualification | Accepted domains, exclusions with enforcement, oracle/version, fixture/results, compiler/optimization/backend identity and invalidation rules. “Qualified” is not a provider-wide boolean independent of these inputs. |
| Upstream provenance and distribution | Repository/tag/commit, source hashes, configuration, generated inputs, patch set, file licenses, notices and rights-review disposition. |

This manifest has no execution authority in RTP.1. No registration API, plugin
loader, generic dispatcher or competing import catalogue is introduced.

### Coherent ownership domains

| State family | Required coherent boundary |
| --- | --- |
| Allocation | `malloc/calloc/realloc/free`, aligned allocation/deallocation, size queries and runtime-specific object allocation must agree on domain and policy. Core backing ownership is separate from a CRT heap's accounting/free authority. |
| FILE and fd tables | Streams, modes, buffers, locking, descriptor translation, formatted operations, flush/close and exit drain must share their actual runtime instance. Windows HANDLEs remain owned by platform compatibility. |
| Error state | CRT errno/doserrno and invalid-parameter/math policies follow the correct runtime instance and guest thread; Windows last error remains its distinct platform state. Transient host errno is copied/mapped only by an explicit contract. |
| Locale/encoding | Locale handles, ctype tables, codepages, thread/global selection and conversion functions share an instance and version. A copied table may be an explicit immutable input, not a hidden mutable mirror. |
| Arguments/environment | Windows process inputs and each runtime's mutable snapshots/cells have named ownership. Returning argv/envp must preserve guest addressability and the documented lifetime/aliasing. |
| Exported mutable data | One guest storage identity serves direct accesses, imported cells and any accessor functions. Native adapters derive views; they do not maintain conflicting authoritative copies. |
| Exit/initialization | Registration, deregistration, callbacks, reentrant registration, destructor order, stream drain and rollback are a coherent lifecycle. Normal exit, returning cleanup and abnormal exit have separate paths. |
| Exceptions/unwind | Runtime exception objects, personalities, RTTI, handlers and cleanup agree on their ABI; execution owns safe control transfer and Windows owns dispatch. Native host C++ exceptions do not automatically implement guest C++ exceptions. |
| Runtime TLS | Process-wide slot allocation and per-thread payload/destructors are distinct. A CRT-owned TLS index does not make its payload Win32-owned; both must outlive relevant detach/cleanup. |

Multiple CRT instances are allowed when the original composition permits them:
for example, separate statically linked runtimes in two modules, or versioned
runtime families. Model an **occurrence/domain identity**, not one global provider
per DLL spelling. Preserve independent heaps/error/locale/exit state and shared
DLL instances according to actual loader resolution. Do not assume identical
code implies shared state, or different filenames imply independent state.

A host adapter that reaches a different runtime domain must use a qualified
boundary: copying a value, invoking that domain's allocator/free, or passing an
object under an explicitly compatible interface. Do not infer a universal ban
on cross-module allocation: sharing the same real CRT/heap instance is a valid
case. Reject unqualified cross-domain ownership transfer, not legitimate module
composition. [Microsoft CRT boundary contract](https://learn.microsoft.com/en-us/cpp/c-runtime-library/potential-errors-passing-crt-objects-across-dll-boundaries)

## Bounded feasibility experiments

The complete commands, source identities, measured inventories, semantic limits
and concrete blockers are in the [experiment record](runtime-provider-bootstrap/experiments.md).
The three bootstrap binaries and their actual entry/dependency paths are in the
[bootstrap record](runtime-provider-bootstrap/bootstrap.md). Generated binaries,
downloaded toolchains and third-party source trees are disposable and excluded
from this change.

| Experiment | Measured result | What it establishes, and what it does not |
| --- | --- | --- |
| **1. Stateless source/native comparison** | Unchanged musl 1.2.5 files compile to native Linux and Windows COFF. 65,928 `memcmp` and 65,536 `strcmp` sign comparisons match glibc 2.41; 10 `fabs` cases match result bits, errno and FP flags. `fmax` differs on 20 of 100 ordered input pairs. | Mechanical reuse is feasible; actual implementation differences include signed zero and signaling NaNs. No Windows/Darwin equivalence, guest access/fault qualification or timing claim. Current Forge `strcmp` is source-inspected only and normalizes nonzero results to ±1. |
| **2. Stateful component** | Unchanged MinGW v12 `onexit_table.c` passes nine host-harness scenario groups, including growth, injected allocation failures, registration during dispatch and independent tables; final live allocations are zero. | A complete table-operation family is a reusable seam. It needs allocator/lock/type adapters and retains snapshot-dispatch semantics. It does not establish equivalence to legacy MSVCRT/Forge termination behavior or permit native use of guest table pointers. |
| **3. Configured guest provider** | Seven-export component: 3,072 file bytes, 614 virtual `.text` bytes, five MSVCRT imports, two unwind entries. Four leaf exports with link GC: 2,048 / 224 bytes, zero imports. Source-only leaf selection yields the same metrics. | Source selection and link roots reduce a declared component. This is not a full CRT or Wine reduction. DLLs were designed without automatic module lifecycle; no application startup was replaced. |
| **3. Reachability controls** | Four exports with GC disabled retain all five imports and two unwind entries. Exporting the registration function-pointer data cell retains four imports and one unwind entry despite removing the function's named export. | Export count alone is not a dependency closure. Data/address-taken roots and unwind metadata must survive pruning. The partial data-root build is a control artifact, not a coherent recommended provider. |
| **4. Original bootstrap inspection** | Default-startup C/UCRT: 91,136 bytes, 49 named imports from nine DLL identities. C++/libc++: 163,840 bytes, 66 from eleven. Go: 2,219,008 bytes, 46 from kernel32 alone. Two independent directories reproduce each hash. | Three real runtime families retain normal startup. These debug-bearing sizes are inventory facts, not comparative efficiency. No original PE execution or Forge translation was run. |
| **A/E. ABI/IR probe** | Windows `long/wchar_t` sizes are 4/2; Darwin ARM64 8/4. A sample record is 16 versus 24 bytes, with its pointer at offset 8 versus 16. GNU Windows `long double` is 16 bytes; MSVC Windows and Darwin are 8. | Frontend decisions and guest-pointer/ABI semantics must be preserved explicitly. The probe emits IR only; it neither implements a guest-IR provider nor qualifies Forge's LLVM 23 pipeline. |

The component build initially exposed a tooling pitfall: raw MSVC-mode
`lld-link` dropped MinGW unwind-section associations. Structural inspection
caught it. The final reproducer uses `/lldmingw` and preserves the expected
metadata. Only final, corrected artifacts appear in the evidence manifest.
This is a concrete reason to inspect initialization, data and unwind roots rather
than accept successful linkage as provider qualification.

**First provider execution barrier:** source inspection of
`validateEntry` confirms `module.dll` produces `ENTRY_DLL` before body recovery.
The environment has no built Forge CLI/LLVM 23 development installation or
Darwin ARM64 execution. The barrier is source-confirmed, not a fabricated CLI
failure. A zero-import provider therefore does not imply near-term execution
readiness. No production capability was added to get past this barrier.

The bootstrap evidence also narrows two assumptions. The Go image has no PE TLS
directory but allocates and directly accesses dynamic TLS, and its static import
table omits additional DLLs loaded by runtime initialization. Conversely, its
callback registration uses precompiled callback slots: dynamic registration is
not automatically dynamic machine-code generation. A finite admitted slot/target
model is a possible AOT opportunity, still unqualified. The C startup itself
contains a CFG dispatch indirection for TLS initialization. These are concrete
roots and execution requirements, not reasons to change the original entry.

## Licensing and maintainability

The [license/source inventory](runtime-provider-bootstrap/upstreams.md) records
the exact notices inspected. Forge's own policy remains
[licensing and distribution](../licensing.md). This section is an engineering
assessment of obligations and unanswered packaging questions, not legal approval.

| Candidate/route | Confirmed source-level terms to inspect | Distribution and maintenance implication |
| --- | --- | --- |
| Forge/LLVM | Forge and current selected LLVM files use Apache-2.0 with LLVM Exceptions, with additional notices where identified. | Preserve exact notices and assess the exceptions for actual incorporated code; the exception does not license unrelated runtime input. LLVM releases can change IR/build behavior, so qualify updates. |
| Wine | Root and relevant selected implementation files grant LGPL-2.1-or-later; bundled/generated inputs require their own inventory. | Modified source, static combination and replaceable dynamic-library routes have different source/relink/replacement obligations. Whole-program translation/LTO does not erase them. Prefer a reproducible patch series and independently identifiable adapters. |
| ReactOS | Mixed project/file licenses; CRT components cannot be classified solely by the OS project's headline license. | Audit the exact subset and generated dependencies before adoption. No blanket permissive or LGPL characterization is a distribution decision. |
| MinGW-w64 | Its notice includes a ZPL-2.1 default and file-specific public-domain/BSD/LGPL and other notices. | Include startup/import-library/support-file dependencies. Compiler runtime libraries brought by the toolchain have separate licenses. A toolchain release name is not a sufficient bill of materials. |
| musl | MIT license and listed file-specific notices. | Small source subsets are plausible, but preserve the actual selected file notices and internal dependencies. A private fork of full TLS/stdio/platform machinery remains costly regardless of permissive terms. |
| GCC support libraries | The inspected libgcc/libstdc++ support files grant GPL-3.0-or-later with GCC Runtime Library Exception 3.1. | Verify exact files, compilation process and exception applicability for the proposed translated/LTO combination, including its Eligible Compilation Process and Target Code definitions. Do not assume the exception covers arbitrary copied implementation code or IR. |
| Rust/Go | Rust defaults to MIT or Apache-2.0 with recorded file/dependency exceptions; Go's pinned license has BSD 3-clause terms. | Preserve original-binary provenance and all actually incorporated support components. A language's general license is not a substitute for an input artifact inventory. |
| Microsoft public STL source | The pinned public STL source uses Apache-2.0 with LLVM exception. | Preserve applicable notices and inspect built dependencies separately; these terms do not license proprietary UCRT/VCRuntime binaries. |
| Microsoft runtime binaries | Official redistribution documentation identifies designated redistributable files and conditions, including unmodified-file terms. | Neither installed binaries nor source access establishes permission to distribute translated derivatives. Review original-DLL bundling, local transformation and shipped native artifacts separately before distribution. |
| Host library forwarding | Calls into system libraries avoid copying their implementation into the project, subject to the actual platform/SDK terms. | Semantic version drift, SDK/minimum-OS qualification and callback/ABI adapters still need maintenance. “No fork” is not “no maintenance.” |

For every selected component, retain source/tag/commit/archive hashes, generated
inputs, toolchain version, build flags, dependency/export inventory, local patches
and license notices. Test an upstream refresh before declaring low maintenance.
Automate fetch/verify/build/inventory/differential comparison and reject unexpected
dependency or ABI growth. Pinning makes a build repeatable; it does not remove
responsibility for security fixes. Security/bug-fix updates must trigger semantic
and ownership regression tests, including failure paths.

Relative engineering estimates are useful: unmodified original runtime code
avoids a source fork but increases translator/platform coverage; portable leaves
keep patches small but need semantic wrappers; extensive native adaptation of
stateful CRT internals creates a permanent port. No developer-month, percentage
savings or throughput estimate is supported by these experiments.

## Comparative decision matrix

All cells are **derived engineering assessments**, except the explicitly linked
measurements. “High” means conditional potential, not verified support. No
numerical score or universal performance ranking is assigned.

### Fidelity and ownership

| Strategy | Windows semantic fidelity | Guest ABI fidelity | State coherence | Cross-language extensibility |
| --- | --- | --- | --- | --- |
| A: host forwarding | Narrow qualified domains; common error/locale/FP differences. | Adapter required for every admitted shape. | Good for leaves; unsafe if host CRT state leaks into guest domains. | Useful common leaves; weak general bootstrap coverage. |
| B: native source reuse | Depends on source plus platform adaptation; algorithms do not establish CRT fidelity. | Explicit guest layout/memory bridge required. | Good only if component ownership is preserved or deliberately adapted. | Useful across runtimes at real common seams; a full port can become language-specific. |
| C: configured guest PE | Windows-oriented source helps; profile may differ from original runtime. | Original guest compiler layouts retained. | Good within a complete component build; composition still needs owners. | Broad potential for C/C++ libraries and runtime support components. |
| D: original runtime | Strongest fidelity baseline for that exact implementation, conditional on correct translation/platform. | Original machine ABI/data retained. | Original ownership can be preserved. | Essential for embedded Rust/Go and arbitrary existing toolchains. |
| E: guest-aware IR | Depends on new lowering preserving source/guest semantics. | Must explicitly retain guest types/ABI while emitting native IR. | Requires transformed globals/TLS/callbacks and no competing state. | Potentially broad with source availability; substantial frontend/IR assumptions. |
| F: substitution | High only for proved/qualified domains; heuristic identity insufficient. | Signature and call-site proof required. | Only safe at a qualified state boundary. | Reusable optimization, not general runtime support. |
| G: hybrid | Highest practical coverage potential with composition qualification. | Multiple mechanisms share one guest-facing identity contract. | Explicit domains and lifecycle prevent incompatible mixing. | Best architectural fit; does not remove hard runtime requirements. |

### Implementation and maintenance

| Strategy | Compiler complexity | Execution runtime complexity | Platform coverage required | Upstream reuse | Downstream maintenance |
| --- | --- | --- | --- | --- | --- |
| A | ABI/selection and effect summaries. | Marshalling, checked memory, callbacks where admitted. | Small for leaves; hidden host semantics need mapping. | Host implementation. | Per-interface and OS-version qualification. |
| B | Low for host-private leaves; greater for guest-aware memory. | Ownership and platform adaptation can dominate. | Selected component's complete needs. | Direct source reuse. | Small with unmodified files/wrappers; high with internal state ports. |
| C | DLL/multi-image recovery and binding; ordinary guest instrumentation. | Loader/provider lifecycle and stable guest identities. | Reduced declared profile, not necessarily small. | Configured upstream sources. | Reproducible build, component/patch and compatibility upkeep. |
| D | Broad instruction/control/metadata and multi-image support. | Broad Windows/runtime execution mechanisms. | Original implementation's actual needs. | Exact binaries/embedded code. | Less source porting; ongoing input/platform compatibility and rights tracking. |
| E | New semantic transformation/ABI/memory pipeline. | Same ownership/transition needs as other providers. | Cannot erase source platform dependencies by retargeting. | Source IR and metadata. | LLVM-version plus upstream plus adapter maintenance. |
| F | Identity/proof/qualification infrastructure. | Qualified adapters or intrinsic effects. | May eliminate proved leaves; cannot waive retained paths. | Selected known implementations. | Fingerprint invalidation and negative semantic regressions. |
| G | Common binding/provenance plus selected mechanisms. | Domain/lifecycle coordination. | Union of admitted components' needs. | Mix without requiring a full fork. | Composition testing; avoid a separate framework per strategy. |

### Costs, distribution and delivery

| Strategy | Potential execution overhead | Binary footprint | Optimization opportunity | Licensing constraints | Near term / long term |
| --- | --- | --- | --- | --- | --- |
| A | Adapter/check/copy overhead; native routine may help. Unmeasured on Darwin. | Often small if system implementation supplies code. | Specialize marshalling and valid-span checks. | Host/SDK terms; incorporated wrappers have provenance. | Narrow leaf qualification now; remains a selective option. |
| B | Native algorithm plus access adaptation; no measured end-to-end advantage. | Selected components; internal dependency closure matters. | Native compiler/LTO within qualified effects. | Exact source subset and linking route. | Portable leaves now; stateful ports require evidence. |
| C | Guest instrumentation/dispatch; AOT can specialize. | Component reduction is measured; full-CRT savings unmeasured. | Source selection, linker elimination, later cross-image analysis. | Source/build/translated combination terms. | Builds/inventories now; guest DLL execution gated. |
| D | Translated runtime costs depend on instructions, memory and platform services. | Original code/data plus selected translated closure; unmeasured. | Proved closed-world specialization without changing behavior. | Original licenses and redistribution/derivative permissions. | Static inspection now; broad preservation a long-term capability. |
| E | Could avoid recovery and enable LTO; checked effects may inhibit optimizations. | Unknown until matched experiment. | Rich source facts if retained correctly. | Source and IR/linked artifact terms remain. | Research only; benefit over PE path unresolved. |
| F | Can remove qualified translation work; validation/runtime guards may cost. | May remove proved bodies or duplicate guarded alternatives. | Intrinsics, specialization and shared native bodies with preserved guest identity. | Replacement source plus original input rights. | Small explicit import cases now; broader recognition later. |
| G | Composition-dependent; transitions can dominate small calls. | Can select smallest coherent components; no aggregate measurement. | Apply each technique where its proof and costs justify it. | Union of component/distribution obligations. | Recommended staged direction, not a currently supported provider system. |

## Recommended architectural direction

1. **Own the mechanisms Forge must make consistent:** binary evidence/recovery,
   guest memory and execution safety, code/data identities, transitions, and the
   Windows platform contracts exposed to the guest. Use host mechanisms beneath
   these contracts, without making Darwin state authoritative guest state.
2. **Preserve original embedded runtimes.** Treat them as guest programs with
   executable bootstrap and metadata. Do not convert them into lists of runtime
   services to reimplement. Original imported providers are the later fidelity
   baseline when multi-image execution and rights allow it.
3. **Reuse source at demonstrated seams.** Start with bounded algorithms and one
   coherent stateful component. Prefer unmodified source/configuration and
   separately identifiable adapters; reject adaptations that require pervasive
   source forks without a clear advantage.
4. **Qualify specialized guest components against native/source alternatives.**
   A PE retains Windows layout and existing translation instrumentation; source
   selection can reduce unrelated dependencies before Forge sees the binary.
   Let measurements decide which components should be native versus guest.
5. **Use stateful domains as the default selection granularity.** Select individual
   functions only when their state/effects are separable. Keep original legitimate
   CRT instances distinct and preserve same-instance sharing where it exists.
6. **Keep substitution conservative.** Library identity, preconditions, qualified
   semantics and failure behavior are all required. Recognition supplies evidence
   for review, not authority to replace arbitrary machine code.
7. **Defer a production framework and guest-IR path.** First prove the boundary
   with reproducible comparisons and manifests. No current result justifies
   expanding core to a general provider registry or maintaining a new IR frontend.

Incremental native CRT implementation becomes a **bounded qualification and
compatibility mechanism**, not the primary strategy for reaching broad runtime
coverage. Retain current tested behavior; continue direct Win32 compatibility as
inputs require it. For a proposed new stateful CRT cluster, record the comparison
and reason native implementation is preferable before committing to the port.
This is a proposed policy change, not a removal or deprecation in this PR.

## Roadmap dependencies and contract implications

| Requirement | Classification at audited main | Owner/sequence and minimum implication |
| --- | --- | --- |
| Checked guest addresses, single managed execution, typed native services | **Already implemented**, bounded. | Preserve current safety and publication rules in every experiment. |
| Common allocations/backing/page state | **Already planned:** MEM.2a. | Provider allocations use the same address space; no private competing mapping registry. Domain identity can remain outside core until a consumer needs it. |
| Unified access, scoped borrows and minimal VM operations | **Already planned:** MEM.2b. | Access summaries account for callback, mutation, blocking and retained operations. Native pointers cannot escape their authority scope. |
| Fault/effect attribution | **Already planned/proposed:** MEM/EXEC; EXEC.2a supplies bounded evidence. | Preserve site identity and terminal classification; use the recommended versioned diagnostic extension, not an in-place result ABI expansion. |
| Managed stacks and probe recovery | **Already planned:** MEM.3 and MEM.4. | Preserve stack identity/incarnation, safety metadata, native recursion bounds and original startup. No CRT substitution to make probes disappear. |
| Shared events, carrier/thread state and contended waits | **Already planned:** CONC qualification and later implementation. | Runtime TLS/errno belongs to guest threads/domains. Go is a later stress case; it does not pull concurrency into MEM.2. |
| Multi-image AOT, loader roots, data exports and stable guest function identity | **Known deferred capability; newly scoped provider consumer.** | Specify after a bounded provider comparison. Use image occurrence identity, common process ownership and typed binding. Inspection is not execution. |
| Coherent CRT domain/profile/provenance metadata | **Newly scoped architectural requirement.** | Research manifest now; production specification after RTP.2. Reference existing signatures and memory authorities. |
| Internal runtime calling conventions and movable stacks | **Long-term capability exposed by bootstrap evidence.** | EXEC/control and stack consumers must qualify ABIInternal/assembly conventions and continuation changes. Keep current Win64 restrictions. |
| Exception/unwind and context APIs | **Known deferred/long-term capability.** | Separate Windows dispatch from language-owned handlers; qualify native cleanup and state capture before admission. |
| Guest-aware LLVM source integration | **Optional research/optimization.** | Matched PE-versus-IR experiment after a guest-memory/effect contract. No dependency for MEM or first provider comparison. |
| Cross-image LTO, semantic substitution and proof-assisted pruning | **Optional optimization.** | Require stable admitted identities, roots and an unoptimized correctness reference first. |
| Microsoft runtime distribution | **Unresolved rights dependency.** | Review before distributing original or translated runtime artifacts; technical experiments do not grant distribution approval. |

**Contract clarifications to carry into existing work, without reordering it:**
the single memory authority must support allocations whose allocator policy is
owned elsewhere; guest-thread state must not become permanently process-global;
site/code identity should remain image-qualified; service summaries must include
callback/nonlocal/retained effects; and stack ownership must not presume every
future runtime has a permanently fixed C stack. These are boundaries to preserve,
not instructions to implement provider domains, Go stacks or full contexts now.

No evidence requires changing MEM's established implementation order. In
particular, neither whole-runtime preservation nor concurrent execution is a
prerequisite for MEM.1b–MEM.4. A future concrete provider may need a new Win32
adapter, but its source/disassembly must identify the consumer before expanding
MEM.2b's adapter scope.

## Proposed follow-up tasks

Identifiers below are proposals. Each task must follow repository instructions,
commit and push a dedicated branch, open a focused PR against `main`, return its
URL and exact evidence, and leave it unmerged. Report blockers instead of bypassing
admission. Model recommendations are execution guidance, not architectural gates.

| Task | Objective and dependencies | Acceptance and architectural risk | Recommended execution |
| --- | --- | --- | --- |
| **RTP.2a — Comparative leaf qualification** | Compare one byte/string component and one FP operation across current Forge, source reuse, Darwin forwarding and a Windows-built guest body where admitted. Independent preparation; actual checked-borrow optimization follows MEM.2b. | Pin producers/oracles; compare valid, boundary, fault, zero-length, signed-zero/NaN/rounding/error cases as applicable; separate Windows and Wine. Keep original bodies and negative substitution cases. Risk: apparently stateless functions have hidden memory/FP/error effects. | GPT-6.2 Sol, high reasoning for fixture/build work; Astra high for the semantic review. |
| **RTP.2b — Stateful component qualification** | Compare one bounded termination or argv component with the current native owner and an upstream source/guest build. Can proceed with host/source/reference experiments now; guest callback execution waits for required admitted targets. | One owner for registrations/arguments; replacement and failure/rollback/reentry cases; exact patch/configuration inventory; no mixed native/guest authority. Conclude reuse, retain native, or blocked. Risk: lifecycle semantics differ even when simple outputs match. | GPT-6.2 Astra, high reasoning. |
| **RTP.2c — Provider build reproducibility** | Turn the selected experimental component build into an opt-in reproducible input with source/license locks and dependency reports. Depends on a candidate from RTP.2a/b; independent of multi-image execution. | Two clean builds with explained reproducibility, export/import/lifecycle inventories, explicit profile and rejection rules, upstream refresh rehearsal, no default build downloads. Risk: accidentally presenting a leaf subset as a full CRT. | GPT-6.2 Sol, high reasoning. |
| **RTP.3 — Runtime provider architecture specification** | Specify the smallest production boundary supported by RTP.2 evidence, reconciling catalogue, module identities, state domains and lifecycle. Depends on comparison results and stable MEM ownership contracts. | One canonical owner per state family; multiple legitimate CRT instances; function/data exports, aliases, callbacks, rollback and versioned compatibility; no implementation in the specification PR. Risk: a generic framework before a second real composition. | GPT-6.2 Astra, high reasoning. |
| **RTP.4a — Multi-image binding and root qualification** | Specify and then separately implement one EXE plus one bounded provider, after MEM.4 and RTP.3. Preserve original entry and existing gates. | Code/data export identity, rebasing, forwarder policy, ordered attach/failure rollback/detach, cross-image callback and dynamic-lookup rejection; independent reference receipts. Risk: duplicate state, missing roots and stale callable addresses. | GPT-6.2 Astra, high reasoning; split specification/implementation PRs. |
| **RTP.4b — Original provider preservation** | Compare the selected configured provider with an original app-local runtime on one licensed fixture. Depends on multi-image support and the needed platform/callback/exception capabilities. | Same original application startup and observations; version/data/heap/TLS ownership preserved; distribution rights recorded separately. Risk: broadening into unbounded Windows compatibility or inheriting Wine differences silently. | GPT-6.2 Astra, high reasoning. |
| **RTP.5 — Guest-aware IR feasibility** | Compare the same small component as native source, Windows PE and guest-aware IR. Optional; depends on a precise access/effect and callback boundary, not on a new production framework. | Explicit guest layout/pointers/globals; reject unsupported intrinsics/EH/UB assumptions; baseline/O2 and native-code evidence; identify benefit over PE recovery or reject the approach. Risk: optimizer assumptions invalidate guest semantics. | GPT-6.2 Astra, high reasoning. |
| **BOOT.2 — Rust and Go execution requirements qualification** | Build exact MSVC/GNU Rust panic modes and Go runtime cases with original startup; stage instruction/ABI, stack, exception/context and concurrency requirements separately. Source/inventory work can run now; execution follows corresponding MEM/EXEC/CONC gates. | Per-stage receipts and first concrete blockers; preserved GC/PC/TLS/unwind metadata; no stub scheduler/GC or changed panic/preemption mode passed off as original compatibility. Risk: internal ABI and asynchronous-context assumptions exceed normal native calls. | GPT-6.2 Astra, high reasoning. |

RTP.2a/b preparation and source/build inventories can proceed in parallel with
MEM.1b. RTP.3 should consume their findings, not hold up memory implementation.
RTP.4 execution remains blocked by concrete foundations. RTP.5 is optional;
bootstrap inventory work can continue without promising language execution.

## Remaining uncertainties and maintainer decisions

**Unverified:** Darwin forwarding fidelity/cost; end-to-end guest provider
execution; a complete specialized CRT's dependency/footprint reduction; whether
IR integration beats PE translation after transformation costs; broad C++/Rust
unwind support; Go's context/stack/GC execution; and the legal distribution route
for proprietary or copyleft-derived translated combinations. There is no measured
performance or maintenance ranking for these choices.

Maintainer decisions proposed by this report:

1. Accept the hybrid direction and change incremental native CRT work to bounded
   qualification/compatibility work, while retaining existing tested adapters.
2. Select the first leaf and stateful component comparison, with Windows as the
   semantic oracle and Wine recorded separately.
3. Accept explicit compatibility profiles and coherent runtime-instance domains
   as design requirements; defer their production API until RTP.3.
4. Keep the established MEM order and separate multi-image, concurrency and
   exception/context gates.
5. Require per-artifact distribution review before adopting or shipping a runtime
   provider; this investigation selects no license route or upstream dependency.

None requires blocking publication of this investigation for a choice that the
report is meant to make reviewable. The PR itself proposes these decisions and
does not silently install them as production contracts.

## Verification and publication record

Local verification on December 5, 2026:

| Check | Result and limit |
| --- | --- |
| Component reproducer replay | **Passed.** A fresh output directory reproduces all native observations, all five DLL metrics and SHA256 hashes, and the static archive size. Source hashes and generated provenance fields match; the absolute tool installation path is normalized in the checked-in record. Added provenance/qualification annotations are documentary metadata. |
| Bootstrap reproducer replay | **Passed.** C, C++ and Go binaries reproduce the recorded hashes and the complete PE inventory. The PE inventories were also checked against `llvm-readobj`; no target execution is implied. |
| ABI/IR reproducer replay | **Passed.** All three target compilations and source/IR hashes reproduce the record. This is an experimental Clang 18.1.8 frontend comparison, not a Forge LLVM 23.1.5 test. |
| Current catalogue audit | **Passed.** The script exactly reproduces the audited-main count, intersection and source hashes. A later documentation commit changes `tree_head`, not those source inputs. |
| Documentation and evidence | **Passed.** Local link/anchor validation covers the index, report and three supporting narratives; all six JSON files parse, all three Python sources compile, and `bash -n` accepts the bootstrap reproducer. Pinned upstream paths/revisions and license references were checked. |
| Independent review | **Completed.** Separate upstream/architecture, bootstrap and experiment reviews checked their respective claims. Corrections included the Windows Rust exit-guard behavior, per-component license evidence, the MinGW disclaimer path and the scope of exact-return comparisons. |
| `make format-check` | **Blocked before checking sources:** CMake is absent (`make: cmake: No such file or directory`). No formatter settings or coverage were changed. |
| `make lint` | **Blocked by prerequisite:** the repository requests `make provision PRESET=lint` before running lint. The required Forge/LLVM development environment is not provisioned. |
| `make test CONFIG=Debug` | **Blocked by prerequisite:** the repository requests `make provision PRESET=dev` before building/running tests. This does not establish a production test result. |
| Windows/Darwin execution and sanitizers | **Not run.** No fresh Windows oracle, Darwin ARM64 Forge execution, full provider translation or sanitizer qualification is claimed. Historical results remain identified by their original source. |

The final external-reference check resolves all 78 GitHub source paths (77 at
full SHAs and one at the recorded release tag), seven other GitHub resources,
three archive/checksum URLs and 15 of 16 other documentation URLs. The canonical
musl overview returned HTTP 503 during that final check after successful earlier
retrieval; the pinned implementation and license sources remain available.

The change is confined to documentation, original research fixture/reproducer
source and textual evidence. It includes no downloaded upstream source,
generated binary, proprietary runtime, production implementation or test-expectation
change. The PR description records publication identity, whitespace/scope checks
and hosted check state separately; pending hosted checks are not counted as passes.

### Memory and Resource Safety

No production memory or resource lifetime changes are made. Experimental native
comparisons use host-owned buffers, not casts of guest VAs. PE/IR build and
inspection do not execute the Windows artifacts. No admission/publication gate,
original startup path, differential expectation or execution restriction is
weakened. The proposed ownership domains preserve one authoritative address
space and make borrowed/native state explicit; they remain proposals.
