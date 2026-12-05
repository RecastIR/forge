# Upstream implementations and prior art

Research date: 2026-12-05. Supporting evidence for [RTP.1](../runtime-provider-bootstrap-research.md); not production contracts. **S** means source-supported finding; **E** means engineering assessment; **U** means unverified. No execution or performance results were produced by this subtask.

## 1. Pinned source inventory

Selected historical snapshots establish reproducible implementation examples, not claims to be the newest release. LLVM 23.1.5 is independently verified as the audited Forge toolchain revision; the 21.1.3 snapshot was an initial cross-check only. Exact tag resolution used GitHub's commits endpoint, not an abbreviated hash guessed from a page.

| Project | Inspected revision | Scope |
| --- | --- | --- |
| LLVM libc / compiler-rt | `llvmorg-23.1.5`, `392dfff97d29b59d77e5cac6d4b6ef2585fe7117` | Overlay build, Darwin aarch64 entrypoints, builtins build, licenses, LangRef |
| LLVM initial comparison | `llvmorg-21.1.3`, `450f52eec88f728c89a9efd667dbeaf2dad93826` | Same overlay/state conclusion; not Forge's current toolchain |
| Wine | `wine-8.0`, `6677c044abb711f423fadfb61f2c9a37da6ff686` | Upstream base of the historical Debian-patched provider; not an identical source package or binary; msvcrt build, initialization, license |
| MinGW-w64 | `v12.0.0`, `819a6ec2ea87c19814b287e21d65e0dc7f05abba` | CRT configure and license; same snapshot used by the component feasibility experiment |
| musl | `v1.2.5`, `0784374d561435f7c787a555aeab8ede699ed298` | COPYRIGHT, string/math leaf source, atexit ownership, Makefile |
| ReactOS | `0.4.15-release`, `22fb3bb2c1d8196cf501edbb49b3814739f7b016` | CRT build, Wine-derived stdio, onexit source, license |
| ReactOS comparison | `0.4.16-release`, `822e8647792a2c43f033e3e00ed273d59f163c7b` | CRT build file; old stdio path no longer present, so do not attribute old file to new revision |
| Hangover | `hangover-11.16`, `56e385b7ff490edd281b288f420677093563560b` | README, submodule topology, LGPL license |
| FEX | `FEX-2612`, `76adaa0f69d5534cd4d6978983d3a165ae39242c` | ThunkLibs README; old FEX-2501 confirms historical continuity |
| Box64 | `v0.4.4`, `2f130fab1d6e1a4ee8a71dc60cfdfcc839ad192a` | README and libc callback/variadic/nonlocal-transfer wrappers |
| Box86 | `v0.3.8`, `ec278bd7843252d7bfc6e5e91d7074f9c0310de7` | docs/README.md, MIT license |
| QEMU | `v10.1.0`, `f8b2f64e2336a28bf0d50b6ef8a7d8c013e9bcf3` | User-mode manual, GPLv2 license |
| Cosmopolitan | `3.9.2`, `4a7dd31567a5dea14d2ba8902f3e40d3a14f7fd8` | Source-build modes, portability model, ISC license |

musl's canonical cgit was inaccessible through the research tool. The exact upstream source/tag was read via the `ifduyue/musl` mirror; the official [musl description](https://musl.libc.org/about.html) confirms the Linux syscall basis and MIT licensing. The component experiment independently cloned and verified the same source pin. The mirror is a transport, not an alternative implementation.

Machine-readable pins: [selected snapshots](upstream-pins.json) and [updated source checks](upstream-current-pins.json).

## 2. Prior art: what is actually transferable

### LLVM libc overlay

**S:** Overlay mode selects available functions from a static archive ahead of the system libc while using system headers. It specifically excludes routines dependent on implementation-specific ABI, with FILE operations as the example. The pinned Darwin aarch64 entrypoint inventory and standalone-runtime build instructions make selected native algorithm reuse a concrete candidate, not a hypothetical new port. [Overlay mode][llvm-overlay], [Darwin entrypoints][llvm-darwin], [libc build configuration][llvm-cmake].

**E:** This is the strongest direct precedent for drawing the substitution boundary around semantics and ownership instead of around a DLL name. It establishes neither Windows semantics nor guest-pointer access safety. Overlay with Darwin libc means Darwin C objects and errno/locale conventions unless Forge deliberately adapts them. Compile selected source into private, namespaced helpers with explicit wrappers; do not let ordinary ELF/Mach-O interposition silently choose the guest's CRT.

### Wine

**S:** The pinned msvcrt build groups many subsystems under one DLL and links ntdll with delayed advapi32/user32 imports. DllMain initializes exception support, heap, TLS, locks, locale, math, I/O, arguments and signals, and frees corresponding resources during detach. Legacy MSVCRT pins itself through loader state. TLS contains locale and temporary-buffer state; thread detach is observable lifecycle work. [Build list][wine-build], [initialization][wine-init].

**E:** Wine supplies reusable Windows compatibility knowledge and source, but its whole DLL is coupled to an established Windows-like process/loader environment. Eliminating selected public exports does not eliminate DllMain roots. Source-configured components can be smaller, but removing locale, locks, callbacks, error paths or detach work changes a compatibility profile. The previous 153-import experiment measured one build; it was not a lower bound for every reuse design.

### Hangover

**S:** The inspected version uses Wine's WoW64 / ARM64EC support to leave emulation at Windows/Wine syscall or Unix-call boundaries. The 64-bit path uses ARM64EC with FEX. Its submodules pin Wine, FEX and Box64 derivatives. [README][hangover-readme], [submodules][hangover-modules].

**E:** The transferable idea is to retain application/runtime semantics above a deliberate platform boundary. ARM64EC call thunks, runtime CPU emulation, Linux hosting, and Wine's existing loader/exception state are not facilities Forge receives automatically. Forge could emit equivalent explicit transition stubs ahead of time for known code; arbitrary dynamically discovered code would still need admission, not an unrequested emulator fallback.

### FEX

**S:** FEX's guest thunk libraries pack arguments into agreed structures; matching host libraries unpack, call native implementations and return values. Callback packing runs in the reverse direction. A generator derives boilerplate from library headers plus per-function annotations; constructors load the corresponding host side. The inspected README describes callbacks while handling a guest-to-host call. [ThunkLibs][fex-thunks].

**E:** Reuse generation of explicit argument/callback adapters and provider-matching metadata. Do not transplant its special instruction dispatch, dlopen wiring or guest-rootfs assumptions. Header types can automate layout facts, not prove pointer lifetimes, retained callbacks or Windows behavior. AOT adapters must join Forge's guest-memory, execution and reentrancy contracts; generated glue must fail qualification when an annotation is missing.

### Box64 and Box86

**S:** Box64's actual libc wrapper contains callback resolvers, qsort handling, variadic printf handling, guest setjmp/longjmp and numerous ABI-specific wrappers. Box86 explicitly combines guest execution with native libc/libm/SDL/OpenGL and requires a 32-bit host userspace in the pinned version. [Box64 wrapper][box-libc], [Box86 README][box86-readme].

**E:** Wrapping works because someone owns a continuing semantic adapter inventory. This is evidence for scoped forwarding, not evidence that every libc symbol is interchangeable. Box86's equal-width userspace assumption does not carry to Windows LLP64 versus Darwin LP64, and neither project removes Forge's guest-address provenance requirements. Their manual callback and nonlocal-transfer handling warns against treating a function pointer as a callable host address.

### QEMU user mode

**S:** QEMU's documented user-mode interface translates syscalls, converts parameter widths/endian conventions, delivers guest signals and maps guest clone operations to host threads. It also documents memory-model differences as an issue for some applications. The pinned manual names Linux/BSD user-mode targets. [User-mode manual][qemu-user].

**E:** This is precedent for preserving user runtime code while implementing the OS boundary. It depends on dynamic CPU execution and guest OS syscall semantics; it is not a ready Windows-to-Darwin provider. Forge can transfer the semantic separation, ABI conversion tests and fault/state accounting while keeping unsupported code rejected before publication.

### MinGW-w64, ReactOS, musl and Cosmopolitan

**S:** MinGW's CRT configuration permits selecting the default MSVCRT import library, wildcard behavior and optional math/printf facilities; v12 defaults to UCRT. This distribution includes startup objects, import libraries and supplemental implementations, so it is not by itself a standalone replacement for all UCRT/MSVCRT behavior. [CRT configure][mingw-config].

**S:** ReactOS's CRT build already groups string, memory, math, startup, stdio, process, exception and other sources into subcomponents. The inspected old stdio source is Wine-derived LGPL code with Windows text/Unicode state, internal descriptor flags and explicit warnings about downstream changes. [CRT build][ros-build], [stdio implementation][ros-file].

**S:** musl deliberately implements a Linux/POSIX libc and separates small algorithms in individual source files. Its exit-registration source owns a list, locking, allocation and callback invocation; importing that one file still imports lifecycle semantics. [Official overview][musl-about], [atexit implementation][musl-atexit], [Makefile][musl-build].

**S:** Cosmopolitan builds source against its own libc and compiler arrangement, including modes which reduce OS support. [README][cosmo-readme].

**E:** MinGW is attractive for guest-layout helper/source reuse and provider-build experiments; ReactOS offers Windows-oriented source but requires provenance and downstream divergence review. musl is an algorithm donor, not a Windows CRT. Cosmopolitan demonstrates compile-time platform factoring, but recompiling source for a new libc does not preserve an arbitrary existing Windows binary's FILE, exception, TLS or startup ABI.

Optional adjacent prior art: [newlib's documented reentrancy structures](https://sourceware.org/newlib/libc.html#Reentrancy) make explicit context ownership a useful design reference. Its alternate ABI is not a ready substitute for Windows CRT storage.

## 3. Strategy A: native forwarding

**S:** Windows x64 uses LLP64; Apple ARM64 uses LP64, 32-bit signed wchar_t and ABI rules of its own. Microsoft wchar_t is a 16-bit unsigned type. Windows x64 and Darwin ARM64 variadic arguments follow different rules. [Microsoft model][win-model], [Microsoft calls][win-calls], [Microsoft wchar_t][win-wchar], [Apple ARM64][apple-abi].

**E:** Safe candidates are a *qualified subset*, often scalar integer helpers and byte-oriented algorithms operating on proven accessible storage. A function being ISO C does not make forwarding equivalent for binary callers.

| Family | Candidate treatment | Required proof or reason to reject |
| --- | --- | --- |
| memcpy/memmove/memset | Borrow admitted spans or use a guest-aware helper | Bounds, no mapping mutation during borrow, initialized/readable/writable policy, overlap semantics and partial-fault visibility; bulk host operations can reorder accesses |
| strlen/strcmp/memchr | Bounded guest scan or validated complete range | Native vector reads can exceed a guest-visible boundary; NUL termination must be found without unsafe probing |
| memcmp/strcmp return | Qualify actual result or prove caller observes only sign | ISO C promises sign, but existing binary callers may inspect magnitude; C specification alone is weaker than a concrete Windows implementation |
| fabs/copysign/classification | Small per-operation candidates | Payloads, signed zero, signaling NaNs, FP exception observability and exact target lowering |
| transcendental math | Retain candidate, do not qualify by a few finite values | Rounding, subnormals, NaN behavior, errno, fenv and historical CRT differences |
| wide strings / long-based parsing | Explicit guest-width algorithm or adapter | Never forward guest wchar_t/long layouts as Darwin types; conversion may change pointer identity or observability |
| printf/scanf and va_list | Guest argument decoder plus qualified formatting component | Guest varargs are not a host va_list; format dialect, %n, width, locale, error and floating behavior are additional contracts |
| FILE, locale handles, errno pointers | Preserve provider-owned state or qualify a whole component | Host object representation and lifetime differ; copying a header creates competing authoritative states |
| qsort/bsearch / retained callbacks | Generated transition adapter after callback qualification | Identity, guest thread, synchronous nesting, possible faults/nonlocal transfers and retained-lifetime policy |

Guest pointers remain guest values. An adapter must resolve/borrow only through Forge's admitted mapping mechanism, translate host-returned pointers back to the same guest object and offset, and preserve nulls and lifetimes. A native static string may require a provider-owned guest allocation; publishing a host address as a guest integer is not an adapter.

Host errno may be transient scratch for a call, but the selected guest CRT instance owns the authoritative guest errno. Locale cannot be silently inherited from the machine running Forge. Reentrant calls must see the same guest process/thread/provider state before and after callbacks, and borrowed spans may not remain valid through arbitrary nested mapping mutation.

Forwarding has a potential code-size and CPU advantage for substantial operations, but transition checks, copying and callback traffic may outweigh it for small functions. No overhead claim is measured here.

## 4. Strategy B: source-level native reuse

### Portable algorithms versus implementation substitution

**E:** Compile a portable leaf implementation behind a private helper name, keep guest-sized operands explicit at the boundary, and treat host code as an implementation detail. This is different from replacing all of `msvcrt.dll` with libc under another name. Source compilation against host headers changes long, wchar_t, struct layouts, TLS model and C++ ABI before Forge sees the result.

| Source | Independent build evidence | Platform/state adaptation | Maintenance assessment |
| --- | --- | --- | --- |
| LLVM libc | Overlay archive and per-target entrypoint files | Guest memory adapters; qualify each semantic family; no automatic Windows errno/locale | Strong first candidate for selected functions; prefer upstream runtime build/configuration |
| compiler-rt | Builtins CMake supports standalone construction; Windows-specific chkstk and arch sources are listed | Separate pure arithmetic helpers from stack probing, atomics and ABI-dependent routines | Strong arithmetic donor; do not replace guest chkstk by the host version merely because names match |
| MinGW-w64 | CRT configure and source/component organization | Keep Windows headers/layout; some files rely on imported MSVCRT/UCRT and startup state | Strong Windows helper candidate; pinned component builds are preferable to a permanent patched whole CRT |
| Wine | Broad reusable Windows implementation, DLL source list | Replace or supply Windows platform calls; isolate provider state and generated Wine build support | Potentially high fidelity, but broad subsystem coupling and LGPL obligations; do not decide wholesale adoption now |
| ReactOS | CRT component lists | Windows SDK/internal headers and mixed source provenance | Investigate isolated components only; old Wine divergence illustrates sync risk |
| musl | Individual algorithms / archive build | Linux syscall, pthread, locale and FILE internals prevent treating whole libc as Windows-compatible | Simple leaf reuse can have small patch sets; stateful reuse is a semantic port |
| Cosmopolitan | Own source/toolchain and tiny/platform build modes | Its libc ABI, startup and platform selection | Useful design reference, weak near-term Windows CRT substitute |

Compiler-rt's pinned [builtins CMake][crt-build] is stronger evidence of build separability than a generic statement that it supports many targets. The source includes Windows stack-probing assembly and compiler-specific helpers alongside portable arithmetic; a compiler runtime is not uniformly stateless.

Automation can generate source inventories, private-symbol renames where supported, ABI/layout assertions, export manifests and build recipes. It cannot infer missing runtime-state ownership or automatically make unsafe source pointers guest-aware. Keep upstream files unchanged when possible, isolate adapters outside upstream trees, record every patch with purpose and an upstream status, and test updates as a new provider revision.

## 5. Strategy E: guest-aware LLVM IR

**S:** LLVM IR already encodes ABI-relevant layouts, offsets, calling conventions, attributes, target intrinsics and memory assumptions. The pinned LangRef defines target data layout, getelementptr, memory intrinsics and poison/undefined behavior. [LLVM language reference][llvm-langref].

**E:** Windows-targeted IR can avoid binary code/data recovery and preserve source-level call/alias facts, but changing its triple to ARM64 Darwin is insufficient. Long has already become i32; aggregate offsets and constants were computed for the source target. Guest pointer values in globals and structs must continue to denote guest addresses. Normal IR pointer loads/stores currently denote compiler-understood memory; they cannot simply become guest accesses by changing the final target.

An experimental translation route would need to account for:

- Distinct guest-address and host-helper storage, including pointer casts, GEPs, comparisons and serialized function addresses.
- All guest loads/stores, atomics and memcpy/memmove/memset intrinsics, including accesses introduced by optimization.
- Guest globals, static TLS and stack objects whose addresses escape into guest-visible memory.
- ABI lowering at entry/exit, indirect-call dispatch, callback identity and exception personalities.
- Source-language assumptions already expressed as inbounds, nonnull, dereferenceable, alignment, noalias, range and FP flags; instrumenting after optimizations may be too late to recover required guest fault behavior.
- Target-specific inline assembly, x86 FP80/vector types, intrinsics, stack probes, Windows unwind metadata and security initialization.
- Preservation of EXEC fault/effect ordering, transition state and MEM borrowing/policy checks under cross-module optimization.

Two bounded routes are worth comparing later: (1) freestanding source designed around explicit guest-address accessors; (2) an early, verified guest-memory IR transformation on a tightly restricted IR subset. Neither should start as a general retargeting pass. An unknown intrinsic, unsupported pointer escape or unverifiable address-space mixture must reject qualification.

Advantage over PE: more reliable symbols/call roots, no disassembly loss, better source-driven specialization. Cost: a new semantically critical frontend and optimizer boundary with a continuing LLVM-version qualification burden. Reduced Windows PE providers therefore make the better initial experiment; guest-aware IR is a later research track once a provider contract exists. **U:** No IR-provider runtime, performance or equivalence demonstration was run here.

## 6. Strategy F: compiler-assisted substitution

**E:** Explicit imported identity is a reliable place to *select a candidate*, not proof that its implementation is equivalent. Qualification needs DLL family/version/ordinal or export, source identity/profile, effects, guest-memory behavior, state ownership, callbacks and the observable result contract.

Debug symbols and known static archive fingerprints can help identify bodies. A hash plus a controlled build provenance can establish which exact implementation was seen, but equivalence to the substitute still needs proof or differential qualification. Generic semantic recognition may propose a candidate; it may not silently publish a replacement from a name or shape.

Conservative substitution protocol:

1. Establish identity and caller contract; reject ambiguity and mutable or interposed targets.
2. Prove/qualify the candidate's values, memory effects, faults, FP/error state and callback behavior for an explicit input/profile domain.
3. Keep stateful family selection coherent.
4. Record the transformation, source body identity, qualified substitute revision, assumptions and rejection reason in inspectable output.
5. Preserve the original body or reject publication when proof fails; do not invent a dynamic execution fallback.
6. Run positive, negative and boundary cases at baseline and optimized settings against Windows behavior, with source/library versions captured.

An LLVM intrinsic is also a semantic substitution. Replacing a guest byte loop with a host memcpy may change partial-write order at a protected page. It is acceptable only when the no-fault/accessible-range assumptions are established or the intrinsic is lowered through a guest-aware operation that preserves required effects.

## 7. Strategy G: composition and state ownership

**S:** Microsoft documents that CRT instances can have distinct heap, environment, locale and other state. Even identical code does not permit freeing an allocation in a different heap. Multiple EXE/DLL images can legitimately carry separate static CRT instances. [CRT boundaries][ms-crt-boundary], [CRT composition][ms-crt-files].

**E:** Use function selection for proven stateless leaves; component/provider-instance selection for everything sharing mutable state or object representation. Library-family aliases are resolution metadata, not a reason to collapse all instances into one global CRT.

A useful unit is an **ownership domain**: one authoritative implementation of a set of mutable state and resource protocols. Examples:

- malloc/calloc/realloc/free/aligned allocation and any implicit allocation callers.
- FILE object layout, descriptor table, buffering, text translation, locks and stdio close/flush.
- errno, DOS error state and provider-specific thread data.
- Locale handles, multibyte conversion and cached character tables.
- Argument/environment vectors, exported pointers, mutation and teardown.
- onexit/atexit lists, callbacks, normal/quick/abnormal exit and module unload.
- Exception objects, personality/unwinder state and runtime-specific TLS.

A provider's native implementation may hold opaque host metadata, but any fields observable through guest pointers need one canonical guest representation or a defined synchronization protocol at every access. Duplicating mutable data and hoping call wrappers synchronize it is unsound when application code can load it directly.

Permit multiple provider instances when the original process has multiple CRT instances. Bind imports to the selected module/provider instance; qualify explicit object exchange and preserve original invalid-cross-CRT behavior rather than inventing global interchangeability. The common memory manager can own mappings while each CRT owns allocation policy and metadata; lower-layer sharing is not duplicate ownership.

Composition examples worth testing: original static runtime code + Forge platform services; specialized guest CRT + native stateless math helpers; native source-reused formatting component + provider-owned guest FILE/locale state. The last is harder than selecting independent printf and fopen implementations because it crosses coupled state.

## 8. Licensing and maintenance

The following are source-text findings, not legal clearance for a distribution plan.

| Candidate | Confirmed source terms | Implication / unresolved question |
| --- | --- | --- |
| Forge | Local LICENSE is Apache-2.0 with LLVM exceptions | Does not relicense reused upstream code or application/runtime inputs |
| LLVM libc/compiler-rt | Pinned LICENSE.TXT says Apache-2.0 with LLVM exceptions; compiler-rt also retains older license text | Preserve file notices and any third-party portions; assess exact exception for the artifact rather than assuming every form of embedding is exempt |
| Wine | MSVCRT files state LGPL-2.1-or-later; COPYING.LIB contains LGPL 2.1 | Modified library source/relinking obligations must be met; static AOT fusion and cross-module LTO require an explicit compliance plan |
| MinGW-w64 | Default ZPL-2.1, with prominently marked Public Domain/BSD/LGPL exceptions | Per-file audit; modified-file notices under ZPL; winpthreads and imported material require their actual license |
| ReactOS | Repository COPYING is GPLv2; selected CRT file is Wine-derived LGPL-2.1-or-later | Do not label all CRT code by root license or assume all is permissive; audit each selected source |
| musl | COPYRIGHT says whole library MIT and records inherited notices | Preserve notices, inspect included files and generated artifact acknowledgments |
| Selected GCC support sources | Inspected `unwind-seh.c` and `eh_globals.cc` grant GPL-3.0-or-later with GCC Runtime Library Exception 3.1 | Review exact files and the exception's Eligible Compilation Process and Target Code definitions for translation/LTO; do not assume all copied source or intermediate representations qualify |
| Rust | Default MIT or Apache-2.0, subject to file and third-party exceptions recorded in COPYRIGHT | Inventory incorporated standard-library, unwind and target support components separately |
| Go | BSD 3-clause terms in the pinned LICENSE | Preserve source/binary notices and respect non-endorsement terms; inventory dependencies separately |
| Microsoft public STL source | Apache-2.0 with LLVM exception in the pinned LICENSE.txt | These source terms do not establish rights to proprietary UCRT/VCRuntime binaries or every dependency of a built STL |
| FEX / Box64 / Box86 | Inspected LICENSE files are MIT | Reuse glue only under notices; dependent libraries retain their own terms |
| Hangover | LICENSE is LGPL 2.1; Wine/emulator submodules have their own terms | The umbrella project does not erase submodule licensing |
| QEMU | COPYING is GPLv2 | Prior-art use needs no code import; importing implementation needs separate component/license assessment |
| Cosmopolitan | Root ISC license | Vendored third-party code may differ; root license alone is insufficient for a selected build |
| Microsoft runtime binaries | Redistribution page ties distribution to VS license terms; current redist list forbids modifying the listed files | Availability or permission to redistribute unmodified binaries does not establish permission to ship translated artifacts; user-supplied local transformation and hosted redistribution need separately reviewed terms |

License sources: [LLVM libc][llvm-license], [compiler-rt][crt-license], [Wine][wine-license], [MinGW][mingw-license], [ReactOS root][ros-license] and [selected file][ros-file], [musl][musl-license], [FEX][fex-license], [Box64][box-license], [Box86][box86-license], [Hangover][hangover-license], [QEMU][qemu-license], [Cosmopolitan][cosmo-license], [Microsoft distribution][ms-redist] and [current redist list][ms-redist-list].

Bootstrap source licenses: [GCC exception][gcc-exception] and [selected libgcc grant][gcc-seh], [Rust notices][rust-license], [Go license][go-license], and [Microsoft STL license][stl-license]. The exact bootstrap revisions and source paths are also recorded in [the bootstrap comparison](bootstrap.md).

The compiler-rt website still contains the old MIT/UIUC summary; the pinned source license is authoritative for this investigation. Do not repeat that stale landing-page summary as the current full project license.

### Updating pinned inputs

The inspected snapshots span independent release schedules. LLVM, FEX and Box64
publish versioned release streams; Wine, MinGW and QEMU also require following
their canonical release/tag channels, rather than interpreting an empty GitHub
mirror release feed as inactivity. The selected older musl, Go, Rust and
Cosmopolitan versions are reproducibility inputs, not freshness recommendations.
Every bundled snapshot creates responsibility for monitoring and qualifying
upstream fixes; this investigation does not establish a quantified update cost
or audit every latest release. [LLVM releases](https://github.com/llvm/llvm-project/releases),
[FEX releases](https://github.com/FEX-Emu/FEX/releases),
[Box64 releases](https://github.com/ptitSeb/box64/releases).

Maintainability policy proposed (**E**): lock upstream commit, exact file set, toolchain, build flags, export profile and notice inventory; keep downstream adapters outside upstream source; generate dependency and ABI reports on every update; review every retained patch; run upstream unit tests plus Windows semantic differentials; distinguish functional regressions from upstream security updates. Monitor upstream fixes for included components, not only full releases. Copying a small algorithm without a maintenance provenance record still creates a fork in practice.

No numerical maintenance cost, overhead or binary-size projection is supported by these notes. Source reduction and automated wrappers reduce some recurring work, while platform-state and guest-memory correctness remain Forge responsibilities.

## 9. Architectural assessment

The strongest defensible direction is **preservation first at coherent runtime boundaries, selective reuse inside qualified boundaries**:

1. Keep Forge's core about guest execution, memory, control transitions and inspectable translation.
2. Keep Windows process/loader/TLS/handles/VM/exception compatibility under the platform layer.
3. Preserve original runtime behavior and static runtime code where feasible; build qualified Windows-layout providers when original runtime availability or deployment requires it.
4. Use native algorithm reuse/forwarding as narrowly proven optimizations, not blanket CRT substitution.
5. Reclassify incremental CRT import implementations as a bounded qualification/compatibility mechanism and a source of reference adapters. Do not discard them until alternatives demonstrate equal semantics.
6. Investigate provider metadata and instance/ownership contracts now; defer production API design until at least two candidate routes have concrete qualification evidence.
7. Preserve MEM/CONC/EXEC sequencing. Ensure future mapping lifetimes, callback state and per-thread identities can accommodate provider instances, guest-visible mutable exports and runtime-created stacks without assuming a C main function.

Near-term independently reviewable work: comparative leaf/component qualification, reproducible provider builds and bootstrap manifests. Block full runtime preservation on multi-image binding, guest callbacks, static TLS, fault/exception handling, and whatever actual inspection identifies. Guest-aware LLVM IR should remain an isolated later investigation, not a prerequisite for a reduced PE provider.

## Source references

[llvm-overlay]: https://github.com/llvm/llvm-project/blob/392dfff97d29b59d77e5cac6d4b6ef2585fe7117/libc/docs/overlay_mode.md
[llvm-darwin]: https://github.com/llvm/llvm-project/blob/392dfff97d29b59d77e5cac6d4b6ef2585fe7117/libc/config/darwin/aarch64/entrypoints.txt
[llvm-cmake]: https://github.com/llvm/llvm-project/blob/392dfff97d29b59d77e5cac6d4b6ef2585fe7117/libc/CMakeLists.txt
[llvm-langref]: https://github.com/llvm/llvm-project/blob/392dfff97d29b59d77e5cac6d4b6ef2585fe7117/llvm/docs/LangRef.md
[llvm-license]: https://github.com/llvm/llvm-project/blob/392dfff97d29b59d77e5cac6d4b6ef2585fe7117/libc/LICENSE.TXT
[crt-build]: https://github.com/llvm/llvm-project/blob/392dfff97d29b59d77e5cac6d4b6ef2585fe7117/compiler-rt/lib/builtins/CMakeLists.txt
[crt-license]: https://github.com/llvm/llvm-project/blob/392dfff97d29b59d77e5cac6d4b6ef2585fe7117/compiler-rt/LICENSE.TXT
[wine-build]: https://github.com/wine-mirror/wine/blob/6677c044abb711f423fadfb61f2c9a37da6ff686/dlls/msvcrt/Makefile.in
[wine-init]: https://github.com/wine-mirror/wine/blob/6677c044abb711f423fadfb61f2c9a37da6ff686/dlls/msvcrt/main.c
[wine-license]: https://github.com/wine-mirror/wine/blob/6677c044abb711f423fadfb61f2c9a37da6ff686/COPYING.LIB
[mingw-config]: https://github.com/mingw-w64/mingw-w64/blob/819a6ec2ea87c19814b287e21d65e0dc7f05abba/mingw-w64-crt/configure.ac
[mingw-license]: https://github.com/mingw-w64/mingw-w64/blob/819a6ec2ea87c19814b287e21d65e0dc7f05abba/COPYING
[ros-build]: https://github.com/reactos/reactos/blob/22fb3bb2c1d8196cf501edbb49b3814739f7b016/sdk/lib/crt/CMakeLists.txt
[ros-file]: https://github.com/reactos/reactos/blob/22fb3bb2c1d8196cf501edbb49b3814739f7b016/sdk/lib/crt/stdio/file.c
[ros-license]: https://github.com/reactos/reactos/blob/22fb3bb2c1d8196cf501edbb49b3814739f7b016/COPYING
[musl-about]: https://musl.libc.org/about.html
[musl-atexit]: https://github.com/ifduyue/musl/blob/0784374d561435f7c787a555aeab8ede699ed298/src/exit/atexit.c
[musl-build]: https://github.com/ifduyue/musl/blob/0784374d561435f7c787a555aeab8ede699ed298/Makefile
[musl-license]: https://github.com/ifduyue/musl/blob/0784374d561435f7c787a555aeab8ede699ed298/COPYRIGHT
[hangover-readme]: https://github.com/AndreRH/hangover/blob/56e385b7ff490edd281b288f420677093563560b/README.md
[hangover-modules]: https://github.com/AndreRH/hangover/blob/56e385b7ff490edd281b288f420677093563560b/.gitmodules
[hangover-license]: https://github.com/AndreRH/hangover/blob/56e385b7ff490edd281b288f420677093563560b/LICENSE
[fex-thunks]: https://github.com/FEX-Emu/FEX/blob/76adaa0f69d5534cd4d6978983d3a165ae39242c/ThunkLibs/README.md
[fex-license]: https://github.com/FEX-Emu/FEX/blob/76adaa0f69d5534cd4d6978983d3a165ae39242c/LICENSE
[box-libc]: https://github.com/ptitSeb/box64/blob/2f130fab1d6e1a4ee8a71dc60cfdfcc839ad192a/src/wrapped/wrappedlibc.c
[box-license]: https://github.com/ptitSeb/box64/blob/2f130fab1d6e1a4ee8a71dc60cfdfcc839ad192a/LICENSE
[box86-readme]: https://github.com/ptitSeb/box86/blob/ec278bd7843252d7bfc6e5e91d7074f9c0310de7/docs/README.md
[box86-license]: https://github.com/ptitSeb/box86/blob/ec278bd7843252d7bfc6e5e91d7074f9c0310de7/LICENSE
[qemu-user]: https://github.com/qemu/qemu/blob/f8b2f64e2336a28bf0d50b6ef8a7d8c013e9bcf3/docs/user/main.rst
[qemu-license]: https://github.com/qemu/qemu/blob/f8b2f64e2336a28bf0d50b6ef8a7d8c013e9bcf3/COPYING
[cosmo-readme]: https://github.com/jart/cosmopolitan/blob/4a7dd31567a5dea14d2ba8902f3e40d3a14f7fd8/README.md
[cosmo-license]: https://github.com/jart/cosmopolitan/blob/4a7dd31567a5dea14d2ba8902f3e40d3a14f7fd8/LICENSE
[win-model]: https://learn.microsoft.com/en-us/windows/win32/winprog64/abstract-data-models
[win-calls]: https://learn.microsoft.com/en-us/cpp/build/x64-calling-convention
[win-wchar]: https://learn.microsoft.com/en-us/cpp/build/reference/zc-wchar-t-wchar-t-is-native-type
[apple-abi]: https://developer.apple.com/documentation/xcode/writing-arm64-code-for-apple-platforms
[ms-crt-boundary]: https://learn.microsoft.com/en-us/cpp/c-runtime-library/potential-errors-passing-crt-objects-across-dll-boundaries
[ms-crt-files]: https://learn.microsoft.com/en-us/cpp/c-runtime-library/crt-library-features
[ms-redist]: https://learn.microsoft.com/en-us/cpp/windows/redistributing-visual-cpp-files
[ms-redist-list]: https://learn.microsoft.com/en-us/visualstudio/releases/2026/redistribution
[gcc-exception]: https://github.com/gcc-mirror/gcc/blob/04696df09633baf97cdbbdd6e9929b9d472161d3/COPYING.RUNTIME
[gcc-seh]: https://github.com/gcc-mirror/gcc/blob/04696df09633baf97cdbbdd6e9929b9d472161d3/libgcc/unwind-seh.c
[rust-license]: https://github.com/rust-lang/rust/blob/f6e511eec7342f59a25f7c0534f1dbea00d01b14/COPYRIGHT
[go-license]: https://github.com/golang/go/blob/ed07b321aef7632f956ce991dd10fdd7e1abd827/LICENSE
[stl-license]: https://github.com/microsoft/STL/blob/e36ee6c2b9bc6f5b1f70776c18cf5d3a93a69798/LICENSE.txt
