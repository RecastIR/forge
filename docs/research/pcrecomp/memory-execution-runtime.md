# Memory, execution, runtime providers and host configurations

This chapter is part of **COMP.2**. The primary source revision is
`sp00nznet/pcrecomp@a23ba8b9f765946714590b475222050608df9bfa`; the Forge
comparison baseline is `20b0d8d984ec8a35e253c034d59194d252bf93bb`.
**Source-observed** means inspected implementation, not a passing execution.
**Documented/reported** means an upstream statement. **Derived** identifies an
architectural inference. No commercial game, Windows runtime, macOS runtime or
ARM64 executable was run for this chapter. Independent synthetic experiments,
if available in the accompanying evidence, have their own bounded scope.
See also [translation and certification](translation-and-certification.md) and
[ecosystem, preservation and builds](ecosystem-preservation-build.md).

## 1. There are several runtime contracts

**Source-observed.** A single statement such as “pcrecomp uses native pointers”
or “pcrecomp is reentrant” loses an essential distinction. Its generated-code
families and hosts make different commitments:

| Route | Architectural state and memory | Native integration | Scope established by source |
| --- | --- | --- | --- |
| `recomp32` + `native32` | Global 32-bit registers, a separate guest stack and guest TIB, guest addresses equal host addresses | MSVC x86 assembly bridge to actual Windows APIs; native-to-guest execute-fault trampoline | A **32-bit Windows process**, including on a 64-bit Windows OS; not a native x64 result |
| `recomp32` + `win32hle`, flat | Same global-register ABI; 32-bit guest VA equals 32-bit host pointer | C shims on libc/POSIX/SDL2, explicit callbacks into translated functions | A portable replacement-provider route, with per-API implemented subsets |
| `recomp32` + `win32hle`, based | Global-register ABI; 32-bit VA is an offset in a reserved 4-GiB host arena | Same shim ABI with explicit `hle_ptr` / `hle_va` conversions | Source paths for 64-bit Linux and macOS hosts without widening the guest data model |
| `recomp32_cpu` + application host / `hybrid` | An explicit `CPU *`; the inspected header still dereferences 32-bit values as host pointers | `hybrid` moves between lifted and original native x86 execution using MSVC assembly | Reentrant CPU-state representation; the shared bridge is Windows x86 specific |
| `recomp64_cpu` + SystemES3 `runtime64` | An explicit 64-bit `CPU *`; guest memory is actual host-addressed memory | Win64 MASM thunk, native DLL imports and callback adaptation | Implemented Windows x64-to-Windows x64 host path; cross-ISA portability is not established |

The first four distinctions follow directly from the runtime interfaces,
compile guard, and memory accessors. The fifth requires inspecting the associated
SystemES3 repository, not inferring a complete host from `cpu64.h` alone.
[P01] [P02] [P03] [P04] [P05] [S01]

**Derived.** The useful common boundary is the guest call/state contract plus
explicit host providers. The implementations are not interchangeable backends
of one fully uniform runtime. A game project selects a route and supplies the
remaining dispatch, loader, provider and application-specific behavior.

## 2. Guest address width remains distinct from host width

### 2.1 Based memory is implemented, not merely a portability proposal

**Source-observed.** `recomp_types.h` keeps architectural addresses in 32-bit
values. `ADDR` either returns that address directly, adds a configured constant
`RECOMP_MEM_BASE`, or adds the runtime `g_mem_base`. On a 64-bit `win32hle` host,
initialization reserves a 4-GiB anonymous `PROT_NONE` mapping. The optional
constant-base mode requires the mapping to land at precisely the requested
address; it does not silently select a different base. `hle_ptr(0)` returns host
NULL, and `hle_va` rejects a non-null host pointer outside the arena instead of
truncating it. Guest handles remain `uint32_t`. [P02] [P06]

The arena allocator maintains sorted reserved ranges under a mutex, allocates
in 64-KiB units, excludes the synthetic-import range, and defaults ordinary
allocations below `0x7f000000`. A host may raise the upper limit for its selected
address-space profile. Small heap blocks come from size classes carved from
larger reservations; large blocks have their own reservations. This is neither
“malloc and cast every result down to 32 bits” nor recovery of native C structs
from the original executable. Original pointer-sized fields remain four bytes.
[P07]

Temporary structures passed to the guest use per-thread guest-addressable
scratch with marks and releases. Persistent strings are copied to guest heap
storage. The guest-formatting helper reads guest varargs explicitly, including
guest string addresses; it does not pretend the guest argument block is a native
`va_list`. These are concrete, reusable architectural lessons for width-changing
ABI adaptation. The 256-KiB scratch area is retained per thread in this
implementation. [P08]

### 2.2 Address translation does not establish complete VM semantics

**Source-observed.** An arena reservation immediately remaps its range
read/write. `VirtualAlloc` reads the address, rounded size and allocation type,
but discards the type and never consumes its protection argument. An address
already inside a recorded region returns success without establishing a new
per-page commitment state. `VirtualProtect` reports success and previous
`PAGE_READWRITE`; it changes no protection. Decommit zeroes/remaps bytes
read/write. `VirtualQuery` reports a coarse region view with `MEM_COMMIT` and
read/write protection. This is a consciously small game-host VM surface, not a
qualified Windows VM model. [P07] [P09]

Releasing a based reservation restores `PROT_NONE`, so a later native access can
fault. However `MEM8/16/32/64`, float and double accesses are volatile typed
dereferences after address conversion. These macros do not validate the whole
access extent, guest permission, commitment, mapping incarnation, alignment or
fault context. Conversion back from a host pointer proves membership in the
arena, not access authority within a live allocation. The HLE documentation
explicitly says invalid guest pointer exceptions are not modeled. [P02] [P06]
[P10]

**Derived.** Hardware faults are useful diagnostics but cannot by themselves
implement 4-KiB guest protection on every larger-page host. The allocator's
64-KiB placement handles host allocation granularity; it does not recover the
missing guest page-state distinctions. A contiguous arena also does not establish
shared-backing alias identity, original-binding guarantees across a blocking
operation, or safe resource retirement. No general isolation guarantee follows
from this layout. Native typed memory accesses and host FP operations also require
host endianness, alignment and C-language semantics to match the admitted guest
population; see the translation chapter for those qualification boundaries.

### 2.3 Flat memory and the explicit-CPU family are different

**Source-observed.** On a flat 32-bit host, the HLE allocator uses native mappings
and malloc-family storage. The explicit `recomp32_cpu` header separately assumes
real 32-bit host addresses in register values. Its scalar memory helpers directly
cast and dereference those values; selected 64/128-bit transfers use `memcpy`.
Its portable FS helpers use a simulated base, while its MSVC default uses real
FS intrinsics. It has not automatically inherited the global-register HLE
arena abstraction. `cpu64.h` likewise uses real 64-bit addresses, and GS access
is implemented by MSVC intrinsics or x86-64 assembly. [P03] [P04] [P05] [P11]

**Forge comparison.** Forge's MEM contract separates guest addresses, native
storage, backing identity, view identity, logical commitment, permissions,
mapping revision and access authority. It explicitly does not require one arena
covering the guest address space. ARCH.1 separately distinguishes architectural
address arithmetic from a wide internal carrier and from ABI field widths.
The based HLE is a useful example for **ARCH/RTP marshalling probes**, but its
VM semantics should not replace Forge's authoritative address-space model.
An optional arena optimization would remain a MEM backend choice with the same
checked semantics and host-capability fallback. [F01] [F02]

## 3. Calls, stacks, dispatch and exceptional control flow

### 3.1 Guest calls also consume the native C stack

**Source-observed.** Global-register generated functions have native C function
entries. Direct and indirect call macros push a guest return sentinel, publish
register/flag state, invoke a C function, and reload state afterward. The default
sentinel is `0xdead0000`, with a project override supported. It is not the exact
original instruction's return VA. Native C return control and guest stack
contents therefore serve different purposes. Tail-call macros rely on native
compiler behavior, with a Clang `musttail` variant when available. [P12]

The resolver considers manual overrides, translated dispatch entries and imports;
HLE marks synthetic imports so they are resolved before ordinary entries and
not reused through the translated-function cache. The optional cache is described
for a host that executes one guest thread at a time. This is useful separation of
guest code identity from native entry pointers, but cache validity still depends
on the selected host's replacement and execution rules. [P13]

There is no universal missing-target policy:

| Boundary | Behavior in the inspected source |
| --- | --- |
| Global `RECOMP_ICALL` cannot resolve target | Attempt exception-continuation hook; otherwise log the target/caller and set EAX to zero |
| Global `RECOMP_ITAIL` cannot resolve target | Recognize return sentinel or exception continuation; otherwise log the missing target |
| HLE explicit native-to-guest call misses | Abort through `hle_fatal` |
| Strict HLE import bind has unresolved names | Return failure from host boot |
| Permissive HLE import bind | Install a self-naming stub which aborts when reached |
| SystemES3 Win64 target is inside `.text` but uncatalogued | Report an unknown guest target and abort |
| SystemES3 Win64 target is outside that translated code range | Pass it to the native-call path, including application-specific intercepts |

[P14] [P15] [P16] [S02]

**Derived.** “No runtime interpreter” does not imply fail-closed behavior, and
“all imports bound” does not establish complete control-flow recovery. A research
receipt should identify the resolver, configured fallback policy and whether
original machine code executed. Forge's current admission and typed-failure
boundaries should stay authoritative; adopting a permissive default would change
its correctness contract. [F03]

### 3.2 Callbacks are explicit architectural work

**Source-observed.** `win32hle` decodes arguments from the guest stack, calls its
host implementation, then returns using macros that update guest EAX and apply
stdcall cleanup. Native-to-guest calls use `hle_call_guest`: enter the machine,
resolve the translated entry, save state, push guest arguments and a sentinel,
invoke it, capture the result and restore the outer state. For example, window
procedures and multimedia timer callbacks enter through that path. They are not
host function pointers obtained by casting a guest VA. [P02] [P15] [P17] [P18]

`native32` instead exploits identical 32-bit address and ABI layouts: its bridge
copies guest arguments onto the native stack and measures callee stack cleanup;
its guest code mappings are non-executable, and a Windows execute fault redirects
a native callback into translated code. This mechanism is guarded to MSVC x86.
Its ability to delegate Win32 structs and pointers directly depends on that
matching data model, not just on both operating systems being called Windows.
[P01]

The `hybrid` route is more explicit still: it provides transitions between
lifted and original x86 machine code, and rewrites vtable entries to native
thunks where needed. `native32_set_native` and per-function lifted selections
support execution bisection. Such same-ISA diagnostic techniques are useful for
failure localization, but a result obtained with original guest code enabled
must not be recorded as an entirely translated run. They do not provide a
Windows ARM64 implementation. [P19]

### 3.3 Exceptions vary materially by host

**Source-observed.** `native32/eh32.c` implements guest MSVC C++ frame traversal,
destructor/catch funclet dispatch and host `setjmp`/`longjmp` landing pads. It also
documents an incomplete interaction: its C++ traversal skips `__try` frames, so
cross-family catches and intervening `__finally` behavior are not established.
This is more than “exceptions unsupported,” but less than a full Windows
exception contract. The portable HLE documentation explicitly excludes guest
SEH/C++ exceptions. [P20] [P10]

The separate Win64 helper reads guest `.pdata`/`.xdata`, walks guest stack/register
state, dispatches guest funclets and resumes a translated landing pad with
`longjmp`. It does not use original unwind tables as if they described the newly
compiled native C stack. The SystemES3 loader/interceptor ties throws and callbacks
to the appropriate guest path; this composition still requires its exact pinned
dependency and application. [P21] [S03]

**Forge comparison.** EXEC already distinguishes guest activation, native carrier,
guest control state and terminal outcomes; general unwinding and nonlocal transfer
remain separate admission work. These examples reinforce that a Windows host
cannot bypass those contracts merely because it supplies a native CRT. Future
HOST work should qualify nested callbacks, original return-address observations,
guest/native stack interaction and exceptions at the ABI boundary. [F03] [F04]

## 4. Threading, shared memory and retirement

**Source-observed.** The global-register HLE host serializes translated execution
with one machine mutex. Each host thread has a saved register record and a
simulated TIB/guest stack. Enter/leave nest per thread. Blocking helpers save
state and release the machine; reacquisition restores it. Imports and periodic
backedges can yield so a guest spin loop does not permanently exclude a worker.
This implements multiple guest threads with serialized execution intervals; it
does not establish parallel guest instruction execution. [P22]

HLE `CreateThread` creates a pthread and enters its guest start through
`hle_call_guest`; it tracks suspend/done/exit-code state in a handle object.
Its source explicitly retains that object rather than freeing it when
`CloseHandle` races with an active thread. `TlsGetValue` and last-error state use
host TLS, with a shared 64-slot allocation bitmap. These choices fit the selected
one-guest-thread-per-host-thread model. They are not independent logical guest
thread identities suitable for migration between native carriers or multiple
guest process occurrences. [P23] [P24] [P38]

The context boundary itself needs qualification. `host_lite.c` declares XMM
registers and MXCSR globally, but its `regs_t`, save and restore functions contain
neither. The corresponding `native32` record does contain them. **Source-level
inference:** an HLE yield, thread switch or callback cannot be assumed to preserve
that state; this chapter does not claim a reproduced gameplay failure. The
proper lesson for CPU/EXEC qualification is to observe the whole admitted
architectural state across transitions, even when arithmetic instruction tests
already pass. [P22] [P25]

There are genuine native atomic operations: CPU-struct helpers use MSVC
Interlocked intrinsics or GCC `__sync` operations; HLE Interlocked APIs also use
atomic builtins. Those helpers do not establish a uniform contract for unlocked
guest loads/stores, misalignment, overlapping widths, native device threads,
reclamation and a weaker host memory model. A machine lock plus several atomic
helpers is not evidence that the full x86 memory model has been qualified.
[P26] [P39]

Timers provide a concrete retained-callback case: `timeSetEvent` creates a worker;
`timeKillEvent` marks it killed and waits for an in-flight callback while releasing
the guest machine. This is an actual cancellation/retirement mechanism to study,
not an absence of asynchronous behavior. In contrast, `ReadFile`/`WriteFile`
directly pass translated guest pointers to synchronous POSIX operations and
ignore their overlapped argument. There is no general I/O completion framework
established by those implementations. [P18] [P27]

Process exit is host-process exit (`_exit`, or an Emscripten-specific variant)
after an optional hook and output flush. Host memory, handle/module tables and
register globals are not packaged as independently destroyable process
instances. **Derived:** this is appropriate to a standalone game host, but it
does not establish Forge's embedding, cancellation or multi-process teardown
guarantees. [P28]

**Forge comparison.** CONC requires shared-access semantics that cover generated
code and runtime helpers together, plus explicit guest identity and a mutation
protocol. IO distinguishes resource retention, buffer backing, publication
authority and callback admission. The relevant follow-up is a focused transition
and retirement corpus under those owners, not replacing them with a global
machine lock or host TLS. [F04] [F05]

## 5. Native runtime integration: what is actually provided

**Source-observed.** Windows delegation and non-Windows HLE solve different
problems. `native32` binds original imports to manually supplied shims, guest
module exports or `LoadLibrary`/`GetProcAddress`. HLE binds imported names and
ordinals to synthetic guest VAs for registered C shims. Named HLE imports are
resolved by function name; DLL-qualified semantic identity is not universally
carried by that route. Ordinals are represented by a DLL-and-ordinal name.
[P16] [P29] [P32] [P33]

| Area | Observed mechanism | Qualification / portability boundary |
| --- | --- | --- |
| CRT and startup | Windows paths can delegate imported CRT functions; HLE supplies kernel/locale/environment APIs needed by a translated embedded CRT | `kernel32_crt.c` is not proof of complete MSVCRT/UCRT semantics or interchangeable CRT ownership |
| Heap/VM | Shared guest arena or flat native allocation; heap headers and region records | Small VM subset; see §2; heap handles do not identify independent heaps |
| Files | Windows path mapping, POSIX descriptors, synchronous read/write, directory search and attributes | `CreateFileA` does not enforce its share argument; overlapped arguments are ignored; error/partial-effect semantics require separate checks |
| Handles | Typed slot table; allocation and type-specific closer | Slot values are reused; ordinary table ownership relies on the machine lock, not retained-operation generation tokens |
| Networking | IPv4 BSD sockets, guest structure conversion, socket options, poll-based select and message-based readiness | Socket identity is host fd plus an offset; only a subset of Winsock notification/error/blocking behavior is implemented |
| Windowing/input | C window/message/control implementation, explicit guest window procedures, SDL presentation/input and DirectInput adapters | A substantial shared provider, whose device and message semantics remain per-feature |
| Graphics | Software DirectDraw surfaces; a Direct3D 6-style raster path; optional Objective-C Metal backend | Not a general implementation of later Direct3D versions or all original graphics behavior |
| Audio/video | SDL DirectSound mixing; Bink decoding through optional FFmpeg | WINMM waveOut has a separate silent immediate-completion implementation; working DirectSound does not qualify it |
| Time/timers | Monotonic clock conversion and pthread multimedia timers | Scheduling, callback state and cancellation remain visible guest contracts |
| Module loading | PE mapping/relocation plus a module/resource registry | HLE dynamic `LoadLibraryA` maps resource DLLs without executing their code; system pseudo-modules answer registered shims |

[P07] [P09] [P10] [P17] [P18] [P23] [P27] [P29] [P30] [P31]
[P34] [P35] [P36] [P37]

Some concrete differences matter more than an API count. HLE `ReadFile` breaks
on any non-EINTR failure and then returns success with the accumulated byte
count; `WriteFile` returns failure after an incomplete transfer without
translating that final errno in the shown path. Winsock `recv`/`recvfrom` always
request `MSG_DONTWAIT`; `connect` uses a direct host call; unknown socket options
can be accepted without effect; `WSAAsyncSelect` polls for `FD_READ` from the
message pump. These are source-observed subset decisions and useful adversarial
fixtures for IO/NET, not evidence of general Windows semantics. [P27] [P30]

HLE `LoadLibraryA` may map an otherwise unknown DLL at a relocatable guest
address, but explicitly does not run it. Its `GetProcAddress` branch only resolves
registered system pseudo-modules. A successful mapping therefore proves neither
translated code availability nor initialization, TLS callbacks, arbitrary
dynamic code, or unload safety. The static game integration can separately
compose multiple known translated modules, which is a different capability.
[P29]

**Forge comparison.** RTP already binds providers by requested semantics and
ownership closure, while IO/FS separates guest handle identity, shared open
objects and native descriptor owners. HOST should expose real Windows APIs as
candidate mechanisms/providers behind those boundaries. Matching OS names do
not establish matching pointer widths, callback ABI, CRT version, state domain,
filesystem sharing policy or error behavior. [F05] [F06] [F07]

## 6. Same-OS and cross-host assessment

The following is an **implementation/configuration matrix**, not a list of
independently executed ports. Game execution claims and retained upstream
scenario evidence belong in the ecosystem/qualification assessment.

| Guest → output and host | Evidence inspected | Disposition |
| --- | --- | --- |
| Windows x86 → Windows x86, on a Windows x64 OS | All three requested game CMake files require four-byte pointers for Windows; shared `native32` is MSVC x86 | Implemented route; a 64-bit OS requirement must not be reported as a 64-bit generated executable |
| Windows x86 → Windows x64 executable | No such selected configuration in the three inspected game builds; HLE's 64-bit source path is POSIX-based | Not established by this investigation; this is a bounded evidence statement, not a universal impossibility claim |
| Windows x86 → Windows ARM64 executable | Shared `native32`/`hybrid` use x86 assembly; inspected game Windows builds require x86 | Not established; original or generated x86 running under host emulation is not native ARM64 recompilation |
| Windows x64 → Windows x64 executable | Pinned SystemES3 Win64 CMake, loader, CPU model, MASM thunk and dispatch | Source implementation established; no independent build/run in this investigation |
| Windows x86 → Linux i386 | RA2 Linux script selects a 32-bit toolchain by default; Civ3 requires four-byte pointers and has Linux HLE integration | Source configuration established; gameplay remains upstream-reported |
| Windows x86 → Linux x86-64 | RA2 CMake permits a 64-bit Linux host and uses based HLE memory | Source configuration established; no independent game run |
| Windows x86 → macOS ARM64 / x86-64 | RA2 has native macOS build script and based HLE CMake configuration; shared HLE has Apple/Metal paths | Source configuration established; no inspected game artifact or run establishes ISA execution independently |
| Windows x64 → macOS / Linux | Shared `cpu64` alone is insufficient; inspected complete Win64 host forwards Windows DLLs and uses MASM/x86 GS state | Not established; compiling isolated helpers would not qualify the runtime composition |

[G01] [G02] [G03] [G04] [G05] [P01] [P04] [S01] [S02] [S04]

The reduction in same-OS provider work is real when **data layout, imported
semantics and callable ABI match**. `native32` reuses Windows' 32-bit facilities
and SystemES3's x64 host reuses Win64 facilities. Both still require stack/state
bridges, translated callback entry, exception handling, image mapping and
application environment adaptations. The portable HLE demonstrates the larger
provider surface needed off Windows. These are valuable HOST inputs, with each
combination carrying its own admission and evidence rather than inheriting
support from host compilation. [P01] [S03] [S04]

## 7. Bounded additional repository: SystemES3

| Inventory field | Recorded observation |
| --- | --- |
| Repository | `sp00nznet/systemes3recomp`, <https://github.com/sp00nznet/systemes3recomp> |
| Exact revision | `fc120d678d1ef6f967a3ba61fa1d2288cb13a20c` |
| Status | README calls the project v0.1.0 and reports rendered/playable scenarios; those statements were not reproduced here |
| License | Root MIT license, copyright 2026 sp00nz; no game-content rights inferred |
| Main implementation | C11 runtime, x64 MASM bridge, Python tooling, CMake orchestration |
| Dependencies | CMake ≥3.20; MSVC; MASM for the x64 route; pcrecomp submodule; game-derived generated headers; native Windows/game DLL dependencies |
| Selected input/output | Win64 PE / translated C → native Win64 process for the inspected `es3_runtime64` route; distinct Win32 route also exists |
| Relationship | Consumers of pcrecomp CPU/lifting contracts; game host and cabinet/application adaptations remain in SystemES3 |
| Dependency pin | Its committed `pcrecomp` gitlink is **`035c1eb39e717fef540a67d95bc6437ed37265ec`**, not COMP.2's primary upstream pin |
| Evidence limit | Source inspection of loader/dispatch/build boundary only; no commercial executable acquisition, protection bypass, build or gameplay reproduction |

[S01] [S05] [S06] [S08] [S09]

The Win64 loader maps the original image read/write and non-executable, including
bytes needed as data; it resolves imported function addresses from actual DLLs.
The native thunk copies stack arguments onto the real host thread stack and
loads integer and XMM argument registers. Source inspection also finds explicit
CreateThread/initializer/callback/throw interception. Thus “imports forwarded” is
accurate for the ordinary route but not an excuse to omit guest execution
boundaries. Non-executable original code helps expose accidental native fallback.
[S03] [S04] [S07]

The two pcrecomp revisions must not be conflated: inspecting today's shared
header and an older pinned application's host establishes related designs,
not that this exact combined dependency set builds or runs. A future
reproduction must select one composition, record it and qualify it as a unit.

## 8. Actionable implications for existing Forge tracks

These are proposals, not changes to adopted contracts or production support.

| Finding | Evidence and architectural implication | Owner, priority, dependencies and follow-up |
| --- | --- | --- |
| Width-safe guest-visible storage is a first-class ABI obligation | Based HLE deliberately allocates temporary/persistent guest-visible structures in guest-addressable memory and validates reverse conversion | **ARCH/RTP, high before x86 enablement.** Build a synthetic callback/varargs/structure-marshalling corpus for a 32-bit guest on a 64-bit host; depends on guest ABI descriptors and MEM ownership. Risk: copied pointer fields or retained scratch escaping their lifetime |
| Same-OS forwarding needs an explicit compatibility profile | Windows x86/x64 paths reduce provider work only under matching data/ABI assumptions | **HOST/RTP, high for HOST.0.** Record guest ISA, output ISA, process bitness, ABI, CRT identity and callback mode for each mechanism; qualify before admission. Risk: treating Windows x64 OS as native x64 output |
| Complete context preservation must be observed across transitions | HLE context save omits declared XMM/MXCSR; native32's record differs | **CPU/EXEC/CONC, high for transition qualification.** Add nontrivial GPR/flags/vector/FP/TLS sentinels around service calls, nested callbacks and future yields. Depends on the admitted state profile; no threading implementation requested |
| A runtime fallback is part of evidence identity | Logging misses, aborting import stubs and original-code bisection coexist | **CPU/EXEC/COMP, high.** Include failure/fallback policy and original-code-executed status in reference/generated run receipts. Preserve Forge's typed failure contract. Risk: accepting a game run whose missing path returned a plausible zero |
| Native resources and guest publication require independent lifetimes | Reused handle slots/fd-offset sockets and raw buffer calls are insufficient for retained asynchronous ownership | **IO/FS/NET, high before async support.** Reuse existing identity/retention design and test close/reuse, buffer remap, partial effect and callback cutoff. Dependencies: MEM/EXEC lifecycle; risk: generalizing a serialized synchronous subset |
| Portable memory layout is not portable VM semantics | HLE arena solves pointer width, while reservation/commit/protect are simplified | **MEM, medium.** Preserve logical page state; evaluate an arena only under an existing backend/performance consumer. Dependencies: checked semantics and measurements. Reject replacing the authority model with host protection alone |
| Differential bisection can localize long-run failures | Hybrid/native32 permits original versus translated module/function choices | **CPU/EXEC and future application qualification, medium.** Investigate a diagnostic-only same-ISA bisection profile with deterministic scenarios and explicit executed-code provenance. Depends on HOST and callback equivalence; production AOT remains unchanged |
| Guest unwind metadata must describe guest state | Native32/Win64 reconstruct guest exception progression separately from host C frames | **EXEC/RTP, medium before exception admission.** Retain original metadata and independently qualify unwind/catch/destructor paths. Risk: assuming identical native OS makes generated frames match original unwind tables |

## Source references

All `P` links identify the same primary pcrecomp commit; `S` links identify the
separate SystemES3 commit; `G` links identify the inspected game revisions; `F`
links identify the Forge baseline. Source comments that describe a historical
game result remain upstream reports, even when cited alongside implementation.

[P01]: https://github.com/sp00nznet/pcrecomp/blob/a23ba8b9f765946714590b475222050608df9bfa/runtime/native32/native32.h#L1-L29
[P02]: https://github.com/sp00nznet/pcrecomp/blob/a23ba8b9f765946714590b475222050608df9bfa/runtime/win32hle/win32hle.h#L30-L96
[P03]: https://github.com/sp00nznet/pcrecomp/blob/a23ba8b9f765946714590b475222050608df9bfa/runtime/recomp32_cpu/cpu.h#L70-L149
[P04]: https://github.com/sp00nznet/pcrecomp/blob/a23ba8b9f765946714590b475222050608df9bfa/runtime/recomp64_cpu/cpu64.h#L53-L131
[P05]: https://github.com/sp00nznet/pcrecomp/blob/a23ba8b9f765946714590b475222050608df9bfa/runtime/hybrid/hybrid.c#L1-L44
[P06]: https://github.com/sp00nznet/pcrecomp/blob/a23ba8b9f765946714590b475222050608df9bfa/runtime/recomp32/recomp_types.h#L208-L295
[P07]: https://github.com/sp00nznet/pcrecomp/blob/a23ba8b9f765946714590b475222050608df9bfa/runtime/win32hle/guest_mem.c#L139-L370
[P08]: https://github.com/sp00nznet/pcrecomp/blob/a23ba8b9f765946714590b475222050608df9bfa/runtime/win32hle/guest_mem.c#L374-L456
[P09]: https://github.com/sp00nznet/pcrecomp/blob/a23ba8b9f765946714590b475222050608df9bfa/runtime/win32hle/kernel32.c#L160-L262
[P10]: https://github.com/sp00nznet/pcrecomp/blob/a23ba8b9f765946714590b475222050608df9bfa/runtime/win32hle/README.md#L12-L132
[P11]: https://github.com/sp00nznet/pcrecomp/blob/a23ba8b9f765946714590b475222050608df9bfa/runtime/win32hle/guest_mem.c#L103-L136
[P12]: https://github.com/sp00nznet/pcrecomp/blob/a23ba8b9f765946714590b475222050608df9bfa/runtime/recomp32/recomp_types.h#L1350-L1528
[P13]: https://github.com/sp00nznet/pcrecomp/blob/a23ba8b9f765946714590b475222050608df9bfa/runtime/recomp32/recomp_types.h#L1312-L1349
[P14]: https://github.com/sp00nznet/pcrecomp/blob/a23ba8b9f765946714590b475222050608df9bfa/runtime/recomp32/recomp_types.h#L1451-L1528
[P15]: https://github.com/sp00nznet/pcrecomp/blob/a23ba8b9f765946714590b475222050608df9bfa/runtime/win32hle/host_lite.c#L375-L418
[P16]: https://github.com/sp00nznet/pcrecomp/blob/a23ba8b9f765946714590b475222050608df9bfa/runtime/win32hle/host.c#L16-L74
[P17]: https://github.com/sp00nznet/pcrecomp/blob/a23ba8b9f765946714590b475222050608df9bfa/runtime/win32hle/user32.c#L163-L195
[P18]: https://github.com/sp00nznet/pcrecomp/blob/a23ba8b9f765946714590b475222050608df9bfa/runtime/win32hle/winmm.c#L25-L123
[P19]: https://github.com/sp00nznet/pcrecomp/blob/a23ba8b9f765946714590b475222050608df9bfa/runtime/native32/native32.h#L194-L240
[P20]: https://github.com/sp00nznet/pcrecomp/blob/a23ba8b9f765946714590b475222050608df9bfa/runtime/native32/eh32.c#L1-L100
[P21]: https://github.com/sp00nznet/pcrecomp/blob/a23ba8b9f765946714590b475222050608df9bfa/runtime/recomp64_cpu/eh64.h#L1-L68
[P22]: https://github.com/sp00nznet/pcrecomp/blob/a23ba8b9f765946714590b475222050608df9bfa/runtime/win32hle/host_lite.c#L26-L229
[P23]: https://github.com/sp00nznet/pcrecomp/blob/a23ba8b9f765946714590b475222050608df9bfa/runtime/win32hle/kernel32_crt.c#L28-L96
[P24]: https://github.com/sp00nznet/pcrecomp/blob/a23ba8b9f765946714590b475222050608df9bfa/runtime/win32hle/kernel32.c#L505-L515
[P25]: https://github.com/sp00nznet/pcrecomp/blob/a23ba8b9f765946714590b475222050608df9bfa/runtime/native32/native32.c#L19-L78
[P26]: https://github.com/sp00nznet/pcrecomp/blob/a23ba8b9f765946714590b475222050608df9bfa/runtime/recomp32_cpu/cpu.h#L151-L184
[P27]: https://github.com/sp00nznet/pcrecomp/blob/a23ba8b9f765946714590b475222050608df9bfa/runtime/win32hle/kernel32_ext.c#L106-L179
[P28]: https://github.com/sp00nznet/pcrecomp/blob/a23ba8b9f765946714590b475222050608df9bfa/runtime/win32hle/kernel32.c#L76-L109
[P29]: https://github.com/sp00nznet/pcrecomp/blob/a23ba8b9f765946714590b475222050608df9bfa/runtime/win32hle/module.c#L127-L173
[P30]: https://github.com/sp00nznet/pcrecomp/blob/a23ba8b9f765946714590b475222050608df9bfa/runtime/win32hle/wsock32.c#L41-L433
[P31]: https://github.com/sp00nznet/pcrecomp/blob/a23ba8b9f765946714590b475222050608df9bfa/runtime/win32hle/host_lite.c#L420-L454
[P32]: https://github.com/sp00nznet/pcrecomp/blob/a23ba8b9f765946714590b475222050608df9bfa/runtime/native32/native32.h#L152-L170
[P33]: https://github.com/sp00nznet/pcrecomp/blob/a23ba8b9f765946714590b475222050608df9bfa/runtime/win32hle/pe_loader.c#L110-L145
[P34]: https://github.com/sp00nznet/pcrecomp/blob/a23ba8b9f765946714590b475222050608df9bfa/runtime/win32hle/d3d_metal.m#L799-L845
[P35]: https://github.com/sp00nznet/pcrecomp/blob/a23ba8b9f765946714590b475222050608df9bfa/runtime/win32hle/dsound.c#L278-L302
[P36]: https://github.com/sp00nznet/pcrecomp/blob/a23ba8b9f765946714590b475222050608df9bfa/runtime/win32hle/bink.c#L351-L424
[P37]: https://github.com/sp00nznet/pcrecomp/blob/a23ba8b9f765946714590b475222050608df9bfa/runtime/win32hle/ddraw.c
[P38]: https://github.com/sp00nznet/pcrecomp/blob/a23ba8b9f765946714590b475222050608df9bfa/runtime/win32hle/kernel32.c#L40-L44
[P39]: https://github.com/sp00nznet/pcrecomp/blob/a23ba8b9f765946714590b475222050608df9bfa/runtime/win32hle/kernel32.c#L361-L366
[G01]: https://github.com/sp00nznet/redalert2-recomp/blob/c973ad7f6e04079f89a46ad38a905bcda7070e32/CMakeLists.txt#L14-L107
[G02]: https://github.com/sp00nznet/civ3/blob/672038e48cb295b703a4ab87aa93ce4acd822614/CMakeLists.txt#L1-L85
[G03]: https://github.com/sp00nznet/kotor-recomp/blob/32b287ab3a63e56f48ab9f42137f1b407b1894b7/CMakeLists.txt#L1-L45
[G04]: https://github.com/sp00nznet/redalert2-recomp/blob/c973ad7f6e04079f89a46ad38a905bcda7070e32/build-linux.sh#L1-L27
[G05]: https://github.com/sp00nznet/redalert2-recomp/blob/c973ad7f6e04079f89a46ad38a905bcda7070e32/build-macos.sh#L1-L24
[S01]: https://github.com/sp00nznet/systemes3recomp/blob/fc120d678d1ef6f967a3ba61fa1d2288cb13a20c/CMakeLists.txt#L147-L216
[S02]: https://github.com/sp00nznet/systemes3recomp/blob/fc120d678d1ef6f967a3ba61fa1d2288cb13a20c/src/runtime64/dispatch64.c#L1629-L1753
[S03]: https://github.com/sp00nznet/systemes3recomp/blob/fc120d678d1ef6f967a3ba61fa1d2288cb13a20c/src/runtime64/loader64.c#L34-L99
[S04]: https://github.com/sp00nznet/systemes3recomp/blob/fc120d678d1ef6f967a3ba61fa1d2288cb13a20c/src/runtime64/thunk64.asm#L1-L98
[S05]: https://github.com/sp00nznet/systemes3recomp/blob/fc120d678d1ef6f967a3ba61fa1d2288cb13a20c/LICENSE
[S06]: https://github.com/sp00nznet/systemes3recomp/tree/fc120d678d1ef6f967a3ba61fa1d2288cb13a20c
[S07]: https://github.com/sp00nznet/systemes3recomp/blob/fc120d678d1ef6f967a3ba61fa1d2288cb13a20c/src/runtime64/loader64.c#L164-L306
[S08]: https://github.com/sp00nznet/systemes3recomp/blob/fc120d678d1ef6f967a3ba61fa1d2288cb13a20c/CMakeLists.txt#L1-L35
[S09]: https://github.com/sp00nznet/systemes3recomp/blob/fc120d678d1ef6f967a3ba61fa1d2288cb13a20c/README.md#L21-L57
[F01]: https://github.com/RecastIR/forge/blob/20b0d8d984ec8a35e253c034d59194d252bf93bb/docs/guest-memory-architecture.md
[F02]: https://github.com/RecastIR/forge/blob/20b0d8d984ec8a35e253c034d59194d252bf93bb/docs/research/guest-architecture-extensibility.md
[F03]: https://github.com/RecastIR/forge/blob/20b0d8d984ec8a35e253c034d59194d252bf93bb/docs/research/guest-execution-state-research.md
[F04]: https://github.com/RecastIR/forge/blob/20b0d8d984ec8a35e253c034d59194d252bf93bb/docs/research/concurrent-guest-execution-research.md
[F05]: https://github.com/RecastIR/forge/blob/20b0d8d984ec8a35e253c034d59194d252bf93bb/docs/research/guest-io-execution-architecture.md
[F06]: https://github.com/RecastIR/forge/blob/20b0d8d984ec8a35e253c034d59194d252bf93bb/docs/runtime-provider-architecture.md
[F07]: https://github.com/RecastIR/forge/blob/20b0d8d984ec8a35e253c034d59194d252bf93bb/docs/research/guest-filesystem-architecture.md
