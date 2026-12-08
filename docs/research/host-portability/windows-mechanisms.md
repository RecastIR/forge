# Native Windows mechanisms and runtime delegation

## Status and conclusion

**HOST.0 research, baseline
20b0d8d984ec8a35e253c034d59194d252bf93bb.** This assessment changes no production
target, service, memory policy, public ABI or admission rule. Windows x64 on
macOS ARM64 remains the only production target. Platform statements below are
documented capabilities; proposed mappings are architectural inferences, not
native observations or implemented Windows support. Primary references were
checked on **2026-12-08** and are indexed in [upstream sources](upstream-sources.md).
Experimental outcomes belong to the HOST.0 experiment record, not this assessment.

**Recommendation: retain guest semantics and use a hybrid implementation beneath
them.** Windows has suitable candidate native facilities for private backing,
threads, files, sockets and COFF/PE output. The strongest near-term opportunity is
to run the existing managed, single-threaded guest profile through the shared
lifter on a second host. Native facilities reduce mechanism work; they do not
remove guest pointers, guest resource identity, provider state or lifecycle
adaptation.

The [source audit](source-audit.md) supplies the baseline locations. This document
uses the existing authorities: [MEM](../../guest-memory-architecture.md),
[runtime](../../runtime-architecture.md),
[RTP](../../runtime-provider-architecture.md),
[EXEC.1](../guest-execution-state-research.md),
[CONC.1](../concurrent-guest-execution-research.md),
[IO.1a](../guest-resource-architecture.md),
[IO.1b](../guest-io-execution-architecture.md) and
[FS.1](../guest-filesystem-architecture.md). IO/FS/EXEC/CONC research retains its
own proposed or deferred status; merging its report did not implement those APIs.
NET.1 is an unmerged input and does not supply production Winsock support.

## 1. Memory mechanisms

### 1.1 Preserve the current memory model

The landed MEM.2a.4 address space owns allocation identity, backing records,
views, sparse logical page state, backing-relative realization and commitment
accounting. Its actual byte storage is ordinary C++ allocation, linked constants
or explicitly borrowed storage. There is no current host VM mapping backend.
The accepted MEM D-P6 sparse private mapping mechanism and D-P7 logical decommit
policy are downstream MEM.2b work. In particular, D-P7 removes guest access,
retains native storage, and requires explicit zeroing before recommit.
[MEM implementation and backing strategy](../../guest-memory-architecture.md)

A Windows backend should first preserve this ordinary-storage path. Introducing
VirtualAlloc solely to establish host portability adds a separate memory change
without a current need. When sparse reservation is implemented, the native owner
may reserve a stable range, materialize native storage before publishing guest
commitment, retain it after guest decommit, and release it after every borrower
retires. Selecting that mechanism requires a Windows-specific refinement of
D-P6; it does not silently replace the already selected Darwin mechanism.

### 1.2 Capability-to-contract mapping

| Native capability | Documented behavior | Proposed Forge use and qualification |
| --- | --- | --- |
| VirtualAlloc reservation | MEM_RESERVE takes native address space without allocating committed backing; a requested base is rounded to allocation granularity. [W01] | A backend-private canonical range for a sparse private backing. Guest reservation remains a core allocation with an independent VA. Reject native acquisition failure before publishing guest state. |
| VirtualAlloc commitment | MEM_COMMIT charges native commitment, provides initially zero contents, and need not make physical pages resident immediately. Already committed pages can be committed again without erasure. [W01] | Prepare the native bytes required by a guest transition. Preserve existing contents on repeated guest commit; retain explicit zeroing on recommit under D-P7. Host commit accounting and Forge guest charge remain distinct. |
| VirtualFree | MEM_DECOMMIT returns private committed pages to reserved state; MEM_RELEASE normally requires the original base and zero size and releases the whole reservation. [W02] | Release by the native owner, using its original allocation metadata. Physical decommit is an optional later policy change, not the default translation of guest decommit. Failed preparation must leave published guest contents and accessibility intact. |
| VirtualProtect | Affects committed native pages, fails without changing protections if any page is uncommitted, and imposes reservation/view restrictions. [W03] | Optional host hardening or specialized mechanism. Core's per-guest-view permission remains authoritative. Test ranges spanning native pages and separately reserved regions. |
| Pagefile-backed section | CreateFileMappingW with INVALID_HANDLE_VALUE creates shared backing. SEC_RESERVE allows later native commit, but committed section pages cannot be decommitted with VirtualFree. [W04] | Candidate only when a concrete shared-backing consumer exists. Do not expose private allocation and mapped-section lifecycles as an interchangeable reserve/commit/decommit API. |
| Mapped views and aliases | MapViewOfFile maps a view with selected access and allocation-granularity-aligned offsets. Local views over the same file have documented coherence; remote mappings and file-I/O coherence have exceptions. [W05] | Keep backing identity and offsets explicit. Multiple guest aliases normally resolve to the same canonical bytes without multiple native mappings. Qualify any real OS alias use separately. |
| View and section lifetime | UnmapViewOfFile retires a particular native view; mapping handles and file handles have their own release obligations. [W09], [W16] | Separate move-only owners for a section and its mapped views when needed. A guest close or view removal cannot invalidate native borrowers still settling an admitted operation. |
| Address constraints/placeholders | VirtualAlloc2 and MapViewOfFile3 offer constrained placement and placeholder replacement under documented alignment, exact-range and API-version requirements. [W07], [W08] | Optional capabilities for a named placement consumer. The baseline needs no fixed native address. Discover capabilities and record the admitted OS profile; do not add placeholders as a prerequisite for ordinary backing. |

Query SYSTEM_INFO.dwPageSize and dwAllocationGranularity separately. The former
governs native protection/commit units; the latter governs native allocation
placement. The common 4 KiB page and 64 KiB allocation-granularity combination is
a profile to record, not one interchangeable constant. Guest Windows 4 KiB page
policy and guest allocation rounding remain guest facts even on a host with
different geometry. A file-view offset can need alignment to a larger unit than
its accessible length. [W05], [W06]

### 1.3 Aliases, permissions and decommit

An allocation is not a native reservation, and a guest view is not necessarily a
native view. Two guest ranges may name the same backing bytes with different
permission ceilings. Removing access from one guest alias must not revoke a
different alias's access by globally changing the shared canonical native page.
Conversely, keeping a native mapping accessible must not make an inaccessible
guest view readable. Core's existing checked/proven routes own this distinction.
[MEM aliases and access strategies](../../guest-memory-architecture.md)

Use one canonical native byte view per backing for CPU access. If a future
mapping feature needs two OS views, establish which view is canonical and how
external writers participate in CONC's compatible-access rules. Hardware
coherence does not make C++ races defined or prove that compiler alias analysis
recognizes independently mapped addresses. Never infer noalias from distinct
guest VAs, allocation IDs or host addresses.

Guest decommit must revoke the affected view's authority and publish its charge
change transactionally. It cannot unconditionally discard or zero backing bytes
that another admitted alias still uses. A future shared/file-backed decommit
contract needs an explicit content and alias rule. D-P7's private retained-storage
decision is not evidence for that new rule. The SEC_RESERVE limitation is further
evidence against pretending that all native backing supports the same destructive
operation. [W04]; [MEM transactions](../../guest-memory-architecture.md)

Guest executable permission also does not request PAGE_EXECUTE for guest bytes.
Forge executes generated native text. Its original image bytes and guest heap
remain data, including in a same-ISA profile. A future generated-code publication
mechanism would separately own native W^X transitions and instruction-cache
coherence; VirtualProtect documents the FlushInstructionCache requirement. That
mechanism is not a license to execute original guest instructions. [W03]

### 1.4 Address width, placement and faults

An x86 guest's address arithmetic and pointers remain 32-bit guest values inside
a 64-bit host process. Its canonical backing can live above 4 GiB because a
checked translation produces the native pointer. A below-4-GiB native reservation
is therefore not a general requirement. Preserve each guest profile's address
envelope, wrapping, PE relocation, large-address policy and structure layout;
reject unsupported profiles until independently admitted. Native pointer width
does not widen guest heap capacity or pointer-containing data.

Native access violations, in-page errors and guard faults are host events.
Windows VEH can observe exceptions before stack unwinding, but this provides
neither a precise guest context nor a safe continuation. [W28], [W05] Current
managed accesses publish tagged guest execution faults and return normally
through adapters. Keep that behavior. A backend must distinguish an admitted
guest fault from runtime corruption, failed native paging or an unclassified
generated instruction. Native fault recovery remains gated on EXEC effect
attribution, cleanup ownership and a qualified code-to-guest-state mapping.

**Memory feasibility conclusion:** current ordinary private backing is
architecturally portable without redefining guest semantics. Sparse private
backing has a plausible VirtualAlloc implementation. OS aliases, physical reclaim,
shared/file-backed decommit, host-fault recovery and placement optimizations remain
separate, unqualified capabilities.

## 2. Execution, TLS and retirement

### 2.1 Native carriers and guest identities

CreateThread provides a native execution carrier and a native thread object;
_beginthreadex is an alternative when the selected native CRT's requirements
justify it. Neither creates a Forge guest thread by itself. A future adapter
must establish guest thread token, process occurrence, invocation, guest stack,
provider TLS/error state, code lifetime and entry admission before dispatching
translated code. Native thread completion, joining, handle close and destruction
of guest thread state are separate transitions. [W10], [W11], [W37]

Today the runtime uses a guest Thread record and native thread_local invocation
routing. Guest dynamic TLS lives in the primary thread's Windows process state;
general multi-thread TLS is not implemented.
[instance.h](../../../runtime/src/core/instance.h) ·
[dynamic_tls.cpp](../../../runtime/src/compat/win32/dynamic_tls.cpp)

Keep native TLS for locating the current Forge execution association. Native
TlsAlloc/TlsGetValue or C++ thread_local may implement that routing on Windows.
Guest TLS indices and guest stored values remain provider-owned: their scope
belongs to a guest process/thread, not to all translated occurrences sharing one
host process. A host TLS index must not be published as a guest index. The same
applies to TEB/PEB views, static PE TLS, TLS callbacks and FLS, none of which is
established by native dynamic TLS availability. [W14]

An embedding thread can attach only through an explicit runtime admission
operation. A same-thread synchronous callback may reuse the live guest identity
as today. A foreign native callback needs its own future attachment/queue policy,
stack, retirement pin and serialized ownership; it cannot borrow the original
carrier's TLS. Preserve current rejection until EXEC/CONC qualify that consumer.
[EXEC callbacks](../guest-execution-state-research.md)

### 2.2 Waits, synchronization and cancellation

| Mechanism | Boundary |
| --- | --- |
| std::mutex/condition_variable or Windows SRW/event primitives | Protect native bookkeeping under an explicit ownership order. Their presence does not prove x86 guest memory ordering or permit mixed racy direct/helper accesses. |
| Windows events, semaphores, mutexes, waitable timers | Candidate backing for matching guest resource semantics after IO/CONC admission. Native mutex ownership is tied to a carrier thread, so a model allowing carrier migration needs adaptation. Wait-any/all, abandonment and alertable delivery are distinct contracts. [W26] |
| WaitOnAddress/WakeByAddress | Useful only with stable native address lifetime, compatible accesses and rechecking after wake. The API allows early wakeups. A guest VA converted once is not a retained lifetime grant. [W27] |
| Sleep and host clock/timer APIs | A narrow Windows wait adapter can replace Darwin wait mechanics for the admitted Sleep subset. Sleep(0), indefinite waits, elapsed time and resume admission remain explicit. QPC supplies native interval measurement; a guest timer policy determines exposed units, frequency and determinism. [W29], [W30] |
| Cooperative stop/pause | Signal a request and let generated/runtime code relinquish authority at a qualified boundary. Preserve pending-result propagation, borrowed state and original effect ordering. |
| SuspendThread/TerminateThread | Not an implementation of guest quiescence or safe cancellation. SuspendThread is designed for debuggers and can deadlock with locks held; it provides no coherent materialized guest context. [W13]; EXEC/CONC own future suspension rules. |

A successful stop request is not a stopped thread, a stopped carrier is not a
reaped guest thread, and a suspended host context is not a resumable guest
context. The initial Windows profile should retain current single managed
execution and ordinary native returns, without introducing a scheduler.

### 2.3 Exception and unwind boundaries

Windows x64 generated nonleaf code needs native unwind data appropriate to its
actual stack allocation and saved registers; PE .pdata/.xdata describes native
functions. LLVM-generated code and the selected runtime toolchain must agree on
the native unwinder and exception model. Static inspection and a native stack
walk/exception probe are separate qualification requirements. Original guest
unwind records describe guest functions and cannot simply be reused for optimized
host frames. [W34]

Do not implement guest SEH by forwarding a host CONTEXT or by installing a global
VEH that converts every exception. Guest GPR/flags may reside in shared context
storage or optimized native temporaries; original guest RSP and native RSP
describe different stacks. Clang's own MSVC compatibility document describes
asynchronous SEH limitations. This is a reason to qualify a bounded backend
exception boundary with the exact toolchain, not to infer that all SEH works from
a Windows target triple. [L02], [W28];
[EXEC state and nonlocal control](../guest-execution-state-research.md)

### 2.4 Process termination and startup

Native ExitProcess terminates the embedding host process, including its other
threads and loaded libraries. It is therefore unsuitable as a direct
implementation of a guest ExitProcess service when Forge occurrences share a
host. The current guest service publishes a tagged terminal result and unwinds
the translated chain through normal returns. Keep that path; only the outer
standalone executable adapter maps its final result to a host process exit.
[W12]; [runtime terminal result](../../runtime-architecture.md)

Returning from a native thread procedure, returning from CRT main, returning
from a custom raw PE entry point, guest thread exit and guest process exit are
different observations. Microsoft documents that CRT main return leads to
ExitProcess and that returning from a thread procedure ends that thread; process
termination follows when its last thread ends. [W11], [W12], [W36] The unmerged
[CI.4 PR #70](https://github.com/RecastIR/forge/pull/70) reports a raw-entry return
fixture problem at the separately recorded head in HOST.0's dependency register.
HOST.0 does not adopt its proposed fixture change or alter production entry
semantics. Probe executables intended to report process completion should use
ordinary CRT startup or an explicit, reviewed process-exit entry path and wait
for the process object, not merely a main-thread observation.

## 3. Resources and I/O

### 3.1 Native ownership stays beneath guest identity

Native HANDLE is an opaque host-process value with an object-family-specific
lifetime. CloseHandle is not universal: sockets use closesocket, searches use
FindClose, and loaded DLLs have module release rules. DuplicateHandle can preserve
the same underlying open object and file position; a fresh CreateFileW open
creates a separate open instance. [W16], [W17], [W18], [W21]

The Windows backend should own typed native resources, including acquisitions
that have not yet been published to a guest table. The guest handle binding
retains process scope, incarnation, rights and family semantics. No conversion
from arbitrary guest integer to native HANDLE is admitted. This is authority
checking rather than a promise that a particular guest handle bit encoding is
cryptographically unforgeable. The current three standard slots are not already
a general table. [IO.1a](../guest-resource-architecture.md)

Inheritability, duplication and pseudo-handles need explicit translation. For
example, a guest current-process pseudo-handle cannot grant access to every
occurrence or host thread merely because the native pseudo-handle names the
shared host process. A captured host standard handle should remain owned by the
embedder; the backend should own the qualified duplicate it uses and close that
duplicate exactly once. Socket resources need a distinct native close path and
Winsock initialization lifetime.

### 3.2 File and directory behavior

Windows supplies actual access/share admission and delete-on-close behavior via
CreateFileW and related operations. This offers a stronger native mechanism for
a Windows-host profile than emulating all sharing interactions in a cooperative
Darwin directory. Nevertheless, guest path interpretation, drive/current-directory
scope, allowed roots, UTF-16 data, short-name/namespace policy, file/open identity,
rights and publication stay with FS/IO. A host's current directory and DLL search
state must not silently become the state of every guest occurrence. [W18], [W19];
[FS.1](../guest-filesystem-architecture.md)

A future native delegation profile can let Windows enforce the share mode of
the selected native open, including conflicts with external native actors.
FS must decide how that result maps to its compatibility domain and which older
Windows behaviors it promises. Avoid an independent shadow sharing model that
disagrees with kernel admission. Reparse points, alternate streams, case settings,
network filesystems, deletion variants and privilege checks remain profile
decisions, not automatic preservation results.

Delay destructive acquisition effects until required guest admission is satisfied.
If creation/truncation or a write has occurred and result publication later fails,
record that partial effect. Closing an unpublished owner releases ownership; it
does not undo external file changes. Enumeration ordering and timestamps need
declared comparison rules, and file identity comes from an acquired object, not
from reopening its pathname after a wait.

### 3.3 Synchronous and retained operations

ReadFile/WriteFile and Winsock calls can operate on backend-owned staging buffers.
This permits narrow synchronous adapters without an asynchronous subsystem.
The guest data destination, byte-count output and metadata still need either
proved whole-call stability or original-allocation/view/backing binding under
the IO.1b/MEM contract. A copy into a newly allocated object at the same guest VA
is not completion of the earlier operation. A native read may consume bytes or
advance file position before a later guest publication fails; repeating it to
recover publication would duplicate effects. [W20];
[IO.1b minimum synchronous contract](../guest-io-execution-architecture.md)

Native overlapped I/O is an excellent candidate for future retained-operation
mechanics, but its OVERLAPPED must be host-owned stable native storage associated
with the operation incarnation. Guest OVERLAPPED is guest ABI data, including an
adapted event handle and address-width-dependent fields. A native completion
packet returns native context; it does not directly publish to a guest address
or schedule guest code. IOCP can implement a host queue while guest IOCP/APC/event
semantics remain separately admitted. [W20], [W23], [W24]

CancelIoEx requests cancellation and does not wait. A racing operation may
complete normally, with cancellation, or with another error. OVERLAPPED and
buffer ownership survive until native completion; reclamation also waits for
guest publication/notification disposition. CancelSynchronousIo selects a native
thread's synchronous operations and requires a proven association with the
intended guest operation; reusing a carrier cannot authorize canceling unrelated
host work. [W22], [W25]

Socket close can initiate cancellation while completions remain outstanding.
Nonblocking positive-linger close has its own failure behavior. Thus guest
binding removal, native close, transport shutdown, operation settlement and
backend destruction require the selected NET/IO lifecycle contract even on
Windows. Winsock startup/version selection, SOCKET width, sockaddr/WSABUF
layouts, socket errors, nonblocking readiness and callbacks need explicit
adapters. Native availability does not admit any new Winsock guest API. [W21]

## 4. Native compilation, linking and loading

| Stage | Proposed Windows x64 responsibility | Qualification boundary |
| --- | --- | --- |
| Target configuration | Explicit x86_64-pc-windows-msvc candidate, CPU/features, relocation/code model, OS floor, toolchain and runtime policy. Keep Windows-GNU a distinct alternative. [L01] | Triple parsing and backend availability are necessary, not a complete Forge profile. Reject absent/mismatched target tools and dependencies. |
| LLVM module | Obtain the host data layout from the selected target configuration before target-sensitive lowering/optimization. Use explicit guest integer widths and byte layouts. [L04] | Do not retarget already host-specialized IR by replacing only its triple after optimization. Verify native C ABI descriptors on each host. |
| Native object | COFF x64 sections, relocations, symbols, COMDAT policy and unwind sections. [W38] | Inspect generated type/machine, defined/undefined symbols and relocations. E1 is a mechanism probe, not Forge admission. |
| Native link | lld-link is the reproducible first candidate; link.exe is a separately qualified alternative. Supply explicit Windows SDK import libraries and selected C/C++ runtime dependencies. [L03] | No Apple flags, Mach-O checks or accidental host-default libraries. Preserve current transactional output publication under Windows file semantics. |
| Runtime archives | Build forge_runtime and forge_startup for the same native target, ABI and runtime policy as generated code. C++ implementation remains behind the versioned C ABI. | Archive/member machine validation; configuration identity; no mixing debug/release or incompatible CRT allocation and exception boundaries. |
| Executable | PE32+ x64 with explicit subsystem/startup, imports, relocation/security settings and minimum host contract. [W38] | Static PE validation plus real Windows loading, process completion and observable output. Successful linking alone is insufficient. |
| Native module loading | Backend-owned LoadLibraryExW/GetProcAddress only for deliberately selected native adapters with verified signatures and lifetime. [W31], [W32] | Guest LoadLibrary/import resolution remains RTP/loader work. Do not load and execute an original guest DLL as an implicit same-ISA fallback. |

### 4.1 ABI is two contracts

Windows x64's native ABI passes the first four integer arguments in RCX/RDX/R8/R9
and position-matched floating arguments in XMM0–3, requires caller-provided
32-byte home space, and has stack alignment and nonvolatile register obligations.
Integer scalar returns use RAX; floating returns and aggregates have separate
rules. Varargs and larger aggregates require their own admission. [W33]

LLVM's native C calling convention must match each runtime declaration and
definition. That native call signature is still not the guest function's
signature. Generated bodies carry Forge context/state; guest registers, guest
stack, nonvolatile origins and return protections remain explicitly implemented.
Even with matching ISAs, the guest RCX value need not reside in native RCX at a
runtime boundary. Validate both ABI layers independently.
[service catalogue](../../../runtime/include/forge/service_signature.h);
[program architecture](../../program-architecture.md)

Windows LLP64 keeps int and long at 32 bits while pointers are 64 bits. A future
32-bit guest uses its original 32-bit representation. Both require explicit
layout conversion for pointer-bearing structures, size_t, handles, callbacks and
strings. Identical x64 pointer width does not establish matching structure
packing, signedness, callback signatures or native library state. [W35]

The minimum native ABI probe should call across generated/C boundaries with
more than four scalar arguments, inspect entry stack alignment/home space,
verify selected nonvolatile GPRs and XMM6–15 through an independent assembly
witness, and inspect unwinding from a nonleaf generated function. Returning the
right scalar does not discharge those observations. Original guest ABI and flags
need their own CPU qualification cases; native ABI evidence does not expand the
catalogue's currently rejected FP/vector/aggregate/general callback types.

### 4.2 Startup and version identity

Prefer a conventional native CRT startup for the first integrated artifact,
invoking the same managed registration/run/retirement flow as the current startup
adapter. A freestanding experimental entry may omit CRT only when it truly uses
no CRT-dependent runtime facilities; it should explicitly terminate its process.
Record SDK, compiler, linker, CRT choice and imported module versions or system
profile. Windows-host MSVCRT/UCRT state is not automatically the guest provider's
state. [W36], [L01], [L02];
[RTP state domains](../../runtime-provider-architecture.md)

Native GetProcAddress returns a host function/data address. Store it in a typed
backend slot whose module remains alive; expose the existing guest function
identity or an explicitly admitted guest address. Calling a native function with
guest registers/addresses merely because its name matches is not an adapter.
[W32]

## 5. Same-OS integration alternatives

### 5.1 Approaches

| Approach | Benefits | Costs and admissibility |
| --- | --- | --- |
| A. Portable provider semantics | One semantic implementation and state model can run over different host mechanisms. Existing catalogue adapters and occurrence ownership remain useful. | Host variations still need translation and qualification. Some filesystem or async mechanisms need distinct backend operations. This does not mean reimplementing the host kernel. |
| B. Direct native delegation | Can use Windows behavior and mature facilities with less mechanism emulation for a bounded operation. | A guest import cannot directly become an arbitrary native call. Every pointer, state domain, callback and lifecycle crossing still needs a proof. Broad forwarding couples guest compatibility to the running Windows version. No production delegation set is qualified by HOST.0. |
| C. Hybrid under portable contracts | Keep guest authority and occurrence semantics, use native Windows mechanisms where equivalence and adaptation are established, preserve provider fallback where appropriate. | Requires explicit per-operation admission, clear state ownership and independent native/cross-host evidence. Recommended default; no automatic fallback after an operation has partial effects. |

### 5.2 Required boundary treatment

| Concern | A: portable provider | B: direct delegation | C: recommended hybrid |
| --- | --- | --- | --- |
| Guest pointers | Checked guest access and scoped native derivation. | Valid only with proved layout/access/lifetime; raw casting is rejected. | Staging first; direct borrow only under named MEM authority. |
| Structures/data | Explicit guest wire layout. | Matching SDK type is insufficient proof. | Convert each field, length, handle and embedded pointer; preserve guest padding policy. |
| ABI | Catalogue guest ABI plus host adapter ABI. | Exact native signature/CC and supported argument domain required. | Existing catalogue remains the single signature authority. |
| Resources | Guest binding/incarnation and provider owner. | Native values cannot grant guest authority by numeric equality. | Typed private native owner beneath the guest resource. |
| Thread/context | Guest token and EXEC state. | Native carrier identity cannot substitute. | Explicit carrier association and normal transitions. |
| Last error/errno | Guest/provider cells with declared update/preserve policy. | Capture native error immediately; cannot expose ambient TLS. | Snapshot native result/error before cleanup, then apply guest policy. |
| Callbacks | Admitted guest VA/signature/origin and dispatcher. | Native function pointer cast of guest VA is rejected. | Native trampoline carries retained context; validates EXEC before guest dispatch. |
| Reentrancy | Provider lifecycle and native locks have distinct rules. | Native API may call back inline or on another thread. | Classify each API; release incompatible low-level locks and retain semantic phase ownership. |
| Memory publication | Checked, original-binding access. | Native success does not prove publication authority. | Preserve byte/count/metadata ordering and reject replacement mappings. |
| Cancellation | Guest operation selection and lifecycle. | Native cancellation is only a request. | Bind native token to the original operation; settle completion separately. |
| Partial effects | Provider records effects and does not replay them. | Host API may consume, create, write or move before error. | Return the defined guest outcome without pretending cleanup rolled back effects. |
| Windows versions | Named guest compatibility profile. | Running host behavior may change observable quirks. | Admission matrix records API/OS/filesystem/driver assumptions; select only an established variant. |
| Process retirement | Close admission, drain users, retire owners. | Native process exit would destroy the host. | Retain tagged terminal propagation and occurrence-scoped cleanup. |
| Future x86 guest | Guest pointers/word fields remain 32-bit. | Equal host ISA/OS is no longer present. | Width-specific marshaling over the same 64-bit native mechanisms. |

Native GetLastError is per host thread and may be overwritten even by successful
calls. The adapter must snapshot it before cleanup/logging, preserve the
embedding thread's ambient state where its boundary promises that, and update
the guest thread's slot according to the catalogue. CRT errno and Winsock error
policies retain their own authorities; a separate error domain does not by itself
prove a separate physical Windows TLS cell. [W15]

### 5.3 Candidate categories

These are **selection categories**, not a claim of newly passing qualification.

| Category | Candidate | Present disposition / required proof |
| --- | --- | --- |
| Safe with established equivalence | Existing fixed-width guest-only scalar calculations and already qualified portable service paths, unchanged by host selection. | Reuse applicable evidence only after native toolchain/ABI changes are assessed. No newly delegated Win32 API enters this category in HOST.0. |
| Safe with explicit adaptation | Captured standard output, bounded regular-file operations, wait/clock mechanisms, nonblocking socket operations. | Candidate: native owner plus checked buffers, result/error translation and retirement. Native and Forge-integrated tests required per operation. |
| Safe only under a restricted admission profile | File sharing/delete semantics in selected native namespace/filesystem; typed synchronous callbacks; genuine native library adapters; later overlapped requests. | Pin compatibility profile, allowed flags and environment; qualify callbacks, effects and original-binding publication. Reject unsupported modes before side effects. |
| Requiring independent guest implementation | Guest handles, TLS/last error, process parameters, guest heap/address allocation, function identities, terminal process state, provider CRT tables. | These are guest occurrence/state domains. Native mechanisms can support them but cannot replace their identity or authority. |
| Unsupported or unresolved | General guest SEH/nonlocal unwind, foreign-thread callbacks, arbitrary native DLL forwarding, direct guest pointer/resource leakage, guest execution of original code. | No fallback. Require the responsible EXEC/MEM/RTP/ARCH/IO/NET consumer contract and evidence before admission. |

Functions that appear stateless still need their full contract checked. A native
CRT strcmp, allocator, FILE or atexit registry is not interchangeable solely by
export name. RTP already records result, ownership and callback differences in
bounded experiments. Mixing providers within one state domain must satisfy its
composition contract. [RTP](../../runtime-provider-architecture.md)

## 6. Windows-host enablement gates

The following are downstream obligations, not another authoritative evidence
ledger. HOST's experiment inventory and the owning CPU/MEM/IO ledgers determine
actual outcomes.

| Gate | Required observations before the corresponding consumer is admitted |
| --- | --- |
| H-WIN-MEM-1 | Stable private canonical storage; acquisition failure rollback; guest/host address separation; actual native page/granularity values; release after borrowers; unchanged logical page/accounting semantics. |
| H-WIN-MEM-2 | Sparse reservation/commit, repeated commit, guest decommit/recommit zeroing, host failure before publication, alias preservation and distinct host/guest charge. Shared section claims additionally require native view lifetime and coherence cases. |
| H-WIN-ABI-1 | Native caller/callee stack, scalar arguments/returns, nonvolatile witnesses, object relocations and native unwind; both baseline and optimized generated code. |
| H-WIN-EXEC-1 | Native routing restoration on return/fault/terminal callback; guest TLS/error isolation across occurrences; correct current-invocation checks; no foreign-thread admission; complete native process exit for the standalone adapter. |
| H-WIN-IO-1 | Owned standard-handle capture, invalid/foreign/stale guest binding rejection, partial transfer, immediate error snapshot, original-binding publication and exactly-once native disposal. |
| H-WIN-IO-2 | Inline versus pending completion, cancel/completion race, late native event, original destination retirement/reuse, no callback after EXEC cutoff and no resource reclamation before completion. |
| H-WIN-PROVIDER-1 | Selected provider/state-domain identity, native library/signature/version binding, no raw pointer/function/HANDLE crossing, explicit callback admission and no side-effecting fallback. |
| H-WIN-INTEGRATION-1 | Original PE → normal recovery/lifting → Windows native object/executable → real Windows execution, including failed/unsupported paths, with independently captured original Windows and macOS translated observations. |

The first integrated Windows slice needs the applicable minimal gates, not all
future async/SEH/guest-x86 capabilities. Conversely, a same-ISA successful return
cannot certify the unobserved register, memory, resource or cross-host obligations.

[W01]: upstream-sources.md#w01
[W02]: upstream-sources.md#w02
[W03]: upstream-sources.md#w03
[W04]: upstream-sources.md#w04
[W05]: upstream-sources.md#w05
[W06]: upstream-sources.md#w06
[W07]: upstream-sources.md#w07
[W08]: upstream-sources.md#w08
[W09]: upstream-sources.md#w09
[W10]: upstream-sources.md#w10
[W11]: upstream-sources.md#w11
[W12]: upstream-sources.md#w12
[W13]: upstream-sources.md#w13
[W14]: upstream-sources.md#w14
[W15]: upstream-sources.md#w15
[W16]: upstream-sources.md#w16
[W17]: upstream-sources.md#w17
[W18]: upstream-sources.md#w18
[W19]: upstream-sources.md#w19
[W20]: upstream-sources.md#w20
[W21]: upstream-sources.md#w21
[W22]: upstream-sources.md#w22
[W23]: upstream-sources.md#w23
[W24]: upstream-sources.md#w24
[W25]: upstream-sources.md#w25
[W26]: upstream-sources.md#w26
[W27]: upstream-sources.md#w27
[W28]: upstream-sources.md#w28
[W29]: upstream-sources.md#w29
[W30]: upstream-sources.md#w30
[W31]: upstream-sources.md#w31
[W32]: upstream-sources.md#w32
[W33]: upstream-sources.md#w33
[W34]: upstream-sources.md#w34
[W35]: upstream-sources.md#w35
[W36]: upstream-sources.md#w36
[W37]: upstream-sources.md#w37
[W38]: upstream-sources.md#w38
[L01]: upstream-sources.md#l01
[L02]: upstream-sources.md#l02
[L03]: upstream-sources.md#l03
[L04]: upstream-sources.md#l04
