# Language bootstrap evidence

## Scope and evidence

Audited Forge main: `0f5c3459935a69b7bf609a48b7413ff116f83263`. Supporting evidence for [RTP.1](../runtime-provider-bootstrap-research.md). No production files, gates or runtime behavior change. Generated artifacts remain outside the tracked source tree.

**Measured:** three Windows x64 images built with their default toolchain startup and inspected as PE/COFF. Two independent output-directory reproductions produce byte-identical images and inventories. Import inventories agree between Go `debug/pe` and LLVM `llvm-readobj` 18.1.8. No Windows or Darwin execution took place. No Forge executable was provisioned; this is binary/source feasibility evidence, not a translation result. A compiler's presence or PE build success does not establish support.

**Source evidence:** pinned representative releases, deliberately selected for repeatability rather than described as latest releases. Exact references below. MSVC startup coverage is explicitly documentation-based: no private Visual Studio VCRuntime/UCRT startup source or MSVC-built executable was available. Official Microsoft STL source was inspected. Rust is source-inspected, not compiled in this task. These limitations must remain visible in the main report.

## Experiment 4: source-only reproduction bundle

The supporting reproduction bundle contains:

- [`bootstrap.c`](bootstrap.c)
- [`bootstrap.cpp`](bootstrap.cpp)
- [`bootstrap.go`](bootstrap.go)
- [`inspect-pe.go`](inspect-pe.go)
- [`reproduce-bootstrap.sh`](reproduce-bootstrap.sh)
- [`bootstrap-inventory.json`](bootstrap-inventory.json) (observed results, no binaries)

The three fixture sources exercise C `atexit`/stdio/argv; C++ global constructor and destructor, `thread_local`, `std::string`, `std::runtime_error`, throw/catch; and Go package `init`, a goroutine, channel and formatted output. They retain normal entry selection and the startup objects chosen by the toolchain. Neither `--entry` nor `-nostartfiles` nor `-nostdlib` is used.

Pinned Linux x86-64 tooling:

| Input | Identity | Archive SHA-256 |
| --- | --- | --- |
| LLVM-MinGW UCRT archive | `llvm-mingw-20240619-ucrt-ubuntu-20.04-x86_64.tar.xz`; toolchain recipe tag `20240619`, commit `e3e9f97fab0d880df39dc4237c9e315bfa90fcf6` | `27d33157cc252c29ad6f777a96a0d94176fea1b534ff09b5071485def143b90e` |
| Go archive | `go1.23.2.linux-amd64.tar.gz`; Go source commit `ed07b321aef7632f956ce991dd10fdd7e1abd827` | `542d3c1705f1c6a1c5a80d5dc62e2e45171af291e755d591c5e6531ef63b454e` |

Official downloads: [LLVM-MinGW release](https://github.com/mstorsjo/llvm-mingw/releases/tag/20240619), [Go archive](https://go.dev/dl/go1.23.2.linux-amd64.tar.gz), [Go archive checksum](https://dl.google.com/go/go1.23.2.linux-amd64.tar.gz.sha256). The downloaded Go archive checksum was compared with this official checksum and matches. LLVM archive checksum is an observed identity; no separate upstream checksum attestation was asserted.

`clang --version` identifies 18.1.8, LLVM commit `3b5b5c1ec4a3095ab096dd780e84d7ab81f3d7ff`. The [release build recipe](https://github.com/mstorsjo/llvm-mingw/blob/e3e9f97fab0d880df39dc4237c9e315bfa90fcf6/build-mingw-w64.sh) pins MinGW-w64 `7c9cfe6708cafc83c14a2654308b2db62b126eae`. This is distinct from the separately source-audited MinGW-w64 v12.0.0 commit `819a6ec2ea87c19814b287e21d65e0dc7f05abba`. Do not label the bundled startup as v12.0.0.

Reproduce after obtaining/extracting the pinned toolchains:

```sh
RTP_LLVM_BIN=/absolute/path/llvm-mingw-20240619-ucrt-ubuntu-20.04-x86_64/bin \
RTP_GO_BIN=/absolute/path/go/bin \
RTP_BOOTSTRAP_OUT=/absolute/path/disposable-bootstrap-output \
bash docs/research/runtime-provider-bootstrap/reproduce-bootstrap.sh
```

The script copies fixed source basenames into the disposable output directory and compiles there, uses `-O2 -g -fdebug-compilation-dir=. -Wl,--no-insert-timestamp` for C/C++, and `GOOS=windows GOARCH=amd64 GOAMD64=v1 CGO_ENABLED=0 GOTOOLCHAIN=local go build -trimpath -buildvcs=false` for Go. It writes PE inventories, LLVM import/header/TLS inspection, disassembly, Go build metadata and compiler identity there. Toolchain downloads are not implicit in the script. No binaries or toolchains belong in the PR.

### Results (final reproducible builds)

| Fixture | File bytes | `.text` virtual bytes | Entry RVA | Named imports / DLL identities | x64 exception directory | PE TLS directory |
| --- | ---: | ---: | --- | --- | --- | --- |
| C/UCRT | 91,136 | 6,614 | `0x1350` | 49 / 9 | 396 bytes = 33 12-byte entries | RVA `0x30c0`, 40 bytes |
| C++/libc++ | 163,840 | 7,382 | `0x1350` | 66 / 11 | 444 bytes = 37 entries | RVA `0x3170`, 40 bytes |
| Go | 2,219,008 | 619,404 | `0x6d600` | 46 / 1 | 18,012 bytes = 1,501 entries | absent |

These file sizes include debug/symbol information and are not comparable efficiency benchmarks. Imports include named data imports where present; a count is not a semantic dependency closure. Exception entry counts are format-derived, not observed exception delivery.

| Fixture | SHA-256 |
| --- | --- |
| C/UCRT | `a07bbcbd73fc2146c67d9b4948a44bad55cdc3c9806b5c071672944100dbc913` |
| C++/libc++ | `af1879ca5da66db822444103cb5145982af43b3bf48f6fa1843fa207f1915864` |
| Go | `6c883a06b2543eedc5deac65ca1b6353b1e06c5d5572dccfff11f02d86479292` |

Verified with two complete invocations in `repro` and `repro2`; `cmp` of inventories passed. `llvm-readobj` independently reports respectively 49, 66 and 46 `Symbol:` import entries. GNU objdump on the Go file incorrectly interpreted a compressed debug section as the import table; its import rendering was not used as evidence. The agreement of independent parsers matters here.

### Observed bootstrap paths and implications

**C/UCRT.** Entry `mainCRTStartup` (`0x1350`) calls `__tmainCRTStartup` (`0x1160`), which performs startup-lock/init table handling, TLS initialization, pseudo-relocation, exception filter registration, invalid-parameter setup, FP reset, argument duplication, `__main`, application `main` (`0x13a0`), and CRT exit. The binary contains `__dyn_tls_init` (`0x1560`), `__dyn_tls_dtor` (`0x15e0`), `_pei386_runtime_relocator` (`0x1680`), initializer tables and TLS callback roots. At RVA `0x123c`, TLS initialization calls through `__guard_dispatch_icall_fptr`; it is not a simple direct-call graph. The bundled startup recipe enables CFG. UCRT API-set DLL names span heap, runtime, stdio, private, string, environment, time and math identities, plus KERNEL32; they must not imply independent ownership of one CRT's state. Directly imported platform functions include critical sections, TLS lookup, virtual protection/query, sleep and exception-filter setup. These observations agree with [the bundled MinGW startup source](https://github.com/mingw-w64/mingw-w64/blob/7c9cfe6708cafc83c14a2654308b2db62b126eae/mingw-w64-crt/crt/crtexe.c).

**C++/libc++.** Same startup entry, with `_GLOBAL__sub_I_bootstrap.cpp` at `0x14b0`, `local_value` TLS storage at `0x8008`, and normal destructor registration. Direct dependencies add `libc++.dll` (15 imports including `__cxa_*`, `__gxx_personality_seh0`, C++ allocation and RTTI vtable data) and `libunwind.dll` (`_Unwind_Resume`). Therefore one application function's throw/catch brings both stateful C++ exception ownership and platform unwind dispatch, not merely another C-call wrapper. Inspecting only the executable's imports does not inspect either DLL's own closure. [LLVM's actual SEH bridge](https://github.com/llvm/llvm-project/blob/3b5b5c1ec4a3095ab096dd780e84d7ab81f3d7ff/libunwind/src/Unwind-seh.cpp) passes Windows context/dispatcher data to an Itanium-style personality and uses Windows unwind control transfers. It cannot use Darwin's unwinder by symbol forwarding.

**Go.** Entry `_rt0_amd64_windows` (`0x6d600`) jumps to `_rt0_amd64` (`0x69d60`) and `runtime.rt0_go.abi0` (`0x69d80`); the disassembly retains CPUID, TLS initialization, runtime checks, `args`, `osinit`, `schedinit`, creation of the main goroutine and `mstart`. The image retains `runtime.gcStart`, `newosproc`, `morestack`, `preemptM`, `pclntab` and `findfunctab`. All 46 static import entries name kernel32, including `CreateThread`, `VirtualAlloc`, `TlsAlloc`, vectored handlers, `Get/SetThreadContext`, `Suspend/ResumeThread`, `RtlVirtualUnwind`, `LoadLibraryExW`, `GetProcAddress`, and completion-port calls. No CRT is imported; no PE TLS directory exists. Nevertheless `runtime.wintls` (`0x6dd40`) dynamically allocates a TLS index and calculates offsets into TEB TLS slots, with an arbitrary-pointer fallback. Thus absence of a PE TLS directory is not absence of guest TLS requirements.

The source's `loadOptionalSyscalls` loads `bcryptprimitives.dll` and `ntdll.dll`, and resolves additional procedures. `goenvs` registers a console-control callback. The static import list undercounts the effective dependency graph even before application code. Source refs: [entry](https://github.com/golang/go/blob/ed07b321aef7632f956ce991dd10fdd7e1abd827/src/runtime/rt0_windows_amd64.s), [AMD64 setup](https://github.com/golang/go/blob/ed07b321aef7632f956ce991dd10fdd7e1abd827/src/runtime/asm_amd64.s), [Windows TLS/bridges](https://github.com/golang/go/blob/ed07b321aef7632f956ce991dd10fdd7e1abd827/src/runtime/sys_windows_amd64.s), [Windows platform runtime](https://github.com/golang/go/blob/ed07b321aef7632f956ce991dd10fdd7e1abd827/src/runtime/os_windows.go).

### Concrete experiment limitations/blockers

- New reference execution: unavailable (Linux host, no Windows runner or Wine provisioned for this experiment). Do not substitute Wine output or claim stdout/exit equivalence.
- Native translation execution: unavailable (no Forge executable/Apple ARM64 execution environment). No actual admission outcome is asserted for these three files; any source-audited likely gate must be labeled as such.
- MSVC binary and proprietary CRT source not acquired or redistributed. Rust toolchain/binary was not built; its architecture assessment uses pinned actual source. C++/libc++ supplies the required third materially different runtime family alongside C and Go.
- Debug information is retained to aid provenance/recovery; production stripped-binary recovery remains unqualified.

## Language ecosystem comparison using actual implementation sources

### MinGW C: legacy MSVCRT and UCRT

Source sample: MinGW-w64 v12.0.0 `819a6ec2ea87c19814b287e21d65e0dc7f05abba`; new executable experiment uses the separately pinned bundled commit above. `crtexe.c` includes process-level C/C++ startup tables, a TEB StackBase-derived lock identity, dynamic TLS callback invocation, pseudo-relocation, exception filter setup, FP reset, argument duplication, and normal `exit`/managed `_cexit` decisions. Legacy imports and the UCRT compatibility code differ: `ucrtbase_compat.c` implements `__getmainargs` using environment and argv initialization APIs, rather than making the CRT instances interchangeable.

Startup objects and compatibility routines may be static while core CRT functionality resides in MSVCRT/UCRT DLLs; DLL images have attach/detach paths in `crtdll.c`. `tlssup.c` creates the PE TLS template, index cell and callback directory, with runtime thread initialization/destruction hooks. Pseudo-relocation may require writes through protection changes even though application C source is ordinary. Argument/environment vectors, `_fmode`, termination handlers and mutable export cells belong to the selected CRT instance. Preserve those implementations where qualified; supply guest loader/TLS/virtual-memory/process mechanisms beneath them. Do not discard TLS callbacks or constructor tables as unreferenced data.

References: [crtexe.c](https://github.com/mingw-w64/mingw-w64/blob/819a6ec2ea87c19814b287e21d65e0dc7f05abba/mingw-w64-crt/crt/crtexe.c), [ucrtbase_compat.c](https://github.com/mingw-w64/mingw-w64/blob/819a6ec2ea87c19814b287e21d65e0dc7f05abba/mingw-w64-crt/crt/ucrtbase_compat.c), [tlssup.c](https://github.com/mingw-w64/mingw-w64/blob/819a6ec2ea87c19814b287e21d65e0dc7f05abba/mingw-w64-crt/crt/tlssup.c). Note: `ucrtexe.c` in this source means the Unicode startup wrapper; it must not be confused with UCRT selection.

### MSVC C

**Documentation-supported, not a complete source or binary audit.** Microsoft distinguishes UCRT functions/state, compiler-version-specific VCRuntime features, and always-statically-linked startup objects. `/MD` and `/MT` choose different runtime composition; modern `msvcrt.lib` is startup support for DLL UCRT/VCRuntime, not proof that the binary imports the legacy system `msvcrt.dll`. Default entry initialization establishes the security cookie before protected code, runs initialization and invokes application `main`; DLL startup additionally respects attach/detach order. Original startup should be retained, including failure behavior and security initialization. Exact versions of private startup source and corresponding generated binaries remain future qualification inputs.

References: [CRT library composition](https://learn.microsoft.com/en-us/cpp/c-runtime-library/crt-library-features?view=msvc-170), [CRT initialization](https://learn.microsoft.com/en-us/cpp/c-runtime-library/crt-initialization), [security cookie](https://learn.microsoft.com/en-us/cpp/c-runtime-library/reference/security-init-cookie?view=msvc-170), [DLL startup behavior](https://learn.microsoft.com/en-us/cpp/build/run-time-library-behavior?view=msvc-170).

### MinGW C++ (GCC family)

Source sample: GCC 14.2.0 `04696df09633baf97cdbbdd6e9929b9d472161d3`. Adds libstdc++/libsupc++ RTTI, allocation and exception state to MinGW C startup, with libgcc's target/configuration-specific support. `unwind-seh.c` maps GCC exception actions to Windows `RtlLookupFunctionEntry`, `RtlCaptureContext` and `RtlUnwindEx`; SEH backing does not make its C++ ABI identical to MSVC's. `eh_globals.cc` owns per-thread caught-exception state using compiler TLS or gthread keys. `guard.cc` owns synchronized local-static initialization and failure/retry semantics. `os_defines.h` explicitly marks LLP64 and Windows thread-atexit handling.

Thread backend is a build profile, not universally winpthreads: winpthreads is one candidate. Its actual MinGW v12 `thread.c` obtains TLS, uses `_beginthreadex`, and handles detach cleanup. C++ objects/RTTI/exceptions cannot be split between mismatched native/guest C++ providers merely because function names line up. Normal destruction, thread-local destruction, failed construction and unwind cleanup are roots. Reusing the selected guest C++ runtime plus platform support is coherent; rebuilding one requires pinning ABI/thread/unwind configuration and DLL composition.

References: [GCC SEH](https://github.com/gcc-mirror/gcc/blob/04696df09633baf97cdbbdd6e9929b9d472161d3/libgcc/unwind-seh.c), [exception globals](https://github.com/gcc-mirror/gcc/blob/04696df09633baf97cdbbdd6e9929b9d472161d3/libstdc%2B%2B-v3/libsupc%2B%2B/eh_globals.cc), [static guards](https://github.com/gcc-mirror/gcc/blob/04696df09633baf97cdbbdd6e9929b9d472161d3/libstdc%2B%2B-v3/libsupc%2B%2B/guard.cc), [MinGW config](https://github.com/gcc-mirror/gcc/blob/04696df09633baf97cdbbdd6e9929b9d472161d3/libstdc%2B%2B-v3/config/os/mingw32-w64/os_defines.h), [winpthreads thread.c](https://github.com/mingw-w64/mingw-w64/blob/819a6ec2ea87c19814b287e21d65e0dc7f05abba/mingw-w64-libraries/winpthreads/src/thread.c).

### MSVC C++

Actual public source sample: Microsoft STL `vs-2022-17.11`, commit `e36ee6c2b9bc6f5b1f70776c18cf5d3a93a69798`. `stl/src/xlock.cpp` has compiler-segment global lock initialization and uses CRT locale locks; `cout.cpp` constructs global stream state. These are coherent stateful components even before `main`. VCRuntime RTTI and exception machinery plus x64 `.pdata`/`.xdata` require guest exception contexts and guest frame walks, not native Darwin unwind tables. Multiple permitted CRT instances must retain distinct resources; ownership cannot be globally unified by the same exported spelling. Detailed MSVC binary qualification is outstanding, as noted above.

References: [STL locks](https://github.com/microsoft/STL/blob/e36ee6c2b9bc6f5b1f70776c18cf5d3a93a69798/stl/src/xlock.cpp), [STL cout](https://github.com/microsoft/STL/blob/e36ee6c2b9bc6f5b1f70776c18cf5d3a93a69798/stl/src/cout.cpp), [Microsoft x64 exception mechanism](https://learn.microsoft.com/en-us/cpp/build/exception-handling-x64).

### Clang/LLVM

This is a family of target profiles, not a new universal CRT. A Windows MSVC target inherits the MSVC runtime ABI; the measured LLVM-MinGW GNU target uses MinGW startup/UCRT with libc++, libc++abi and libunwind. compiler-rt builtins are candidates for leaf reuse, while stack probing, exception dispatch and sanitizer runtimes have different platform/state needs. The actual experiment retained `libc++.dll` and `libunwind.dll`, RTTI data imports and an SEH personality. Original runtime identity/configuration must accompany any substitution. Rebuilding C++ sources against Darwin libc++ changes object/exception/locale/thread dependencies; sharing a project name establishes no equivalence.

References: [Clang toolchain](https://clang.llvm.org/docs/Toolchain.html), [LLVM SEH implementation](https://github.com/llvm/llvm-project/blob/3b5b5c1ec4a3095ab096dd780e84d7ab81f3d7ff/libunwind/src/Unwind-seh.cpp), [LLVM-MinGW recipe](https://github.com/mstorsjo/llvm-mingw/blob/e3e9f97fab0d880df39dc4237c9e315bfa90fcf6/build-libcxx.sh).

### Rust Windows MSVC and GNU

Actual source sample: Rust 1.82.0 `f6e511eec7342f59a25f7c0534f1dbea00d01b14`. Compiler-generated C-facing `main` reaches `std::rt::lang_start`/`lang_start_internal`; initialization establishes platform/thread state, application execution is panic-contained, and cleanup flushes stdout. Its generic [thread-exit guard](https://github.com/rust-lang/rust/blob/f6e511eec7342f59a25f7c0534f1dbea00d01b14/library/std/src/sys/exit_guard.rs) is a no-op on Windows in this revision. Windows `sys::init` installs stack-overflow handling and names the main thread. Rust argument parsing reads `GetCommandLineW`; it does not simply consume and alias CRT argv. System allocation uses Windows process-heap APIs with alignment bookkeeping. `std::thread` uses `CreateThread`, with callback closure ownership and stack guarantees. TLS destructors are Rust-owned and invoked by a `.CRT$XLB` callback on thread/process detach.

MSVC panic unwinding uses `_CxxThrowException` and `__CxxFrameHandler3`; exception payload descriptors include image-relative fields. GNU target selects the GCC/libunwind path and MinGW CRT objects/libraries; the target configuration explicitly distinguishes static vs dynamic unwind-library composition. Most Rust code/std may be embedded in the PE even when CRT/system functions are imported, so import replacement is not a general Rust port. `panic=abort` is a legitimate originally compiled profile; changing an existing unwinding binary to abort is a semantic change and not dependency elimination. Rust does not require Forge to implement a language scheduler or GC. It does test guest TLS lifecycle, heap families, compiler intrinsics, unwind/abort separation and native library boundaries.

References (all pinned): [rt.rs](https://github.com/rust-lang/rust/blob/f6e511eec7342f59a25f7c0534f1dbea00d01b14/library/std/src/rt.rs), [Windows init](https://github.com/rust-lang/rust/blob/f6e511eec7342f59a25f7c0534f1dbea00d01b14/library/std/src/sys/pal/windows/mod.rs), [Windows args](https://github.com/rust-lang/rust/blob/f6e511eec7342f59a25f7c0534f1dbea00d01b14/library/std/src/sys/pal/windows/args.rs), [heap](https://github.com/rust-lang/rust/blob/f6e511eec7342f59a25f7c0534f1dbea00d01b14/library/std/src/sys/alloc/windows.rs), [thread](https://github.com/rust-lang/rust/blob/f6e511eec7342f59a25f7c0534f1dbea00d01b14/library/std/src/sys/pal/windows/thread.rs), [TLS detach](https://github.com/rust-lang/rust/blob/f6e511eec7342f59a25f7c0534f1dbea00d01b14/library/std/src/sys/thread_local/guard/windows.rs), [MSVC panic](https://github.com/rust-lang/rust/blob/f6e511eec7342f59a25f7c0534f1dbea00d01b14/library/panic_unwind/src/seh.rs), [panic selection](https://github.com/rust-lang/rust/blob/f6e511eec7342f59a25f7c0534f1dbea00d01b14/library/panic_unwind/src/lib.rs), [GNU link profile](https://github.com/rust-lang/rust/blob/f6e511eec7342f59a25f7c0534f1dbea00d01b14/compiler/rustc_target/src/spec/base/windows_gnu.rs), [MSVC link profile](https://github.com/rust-lang/rust/blob/f6e511eec7342f59a25f7c0534f1dbea00d01b14/compiler/rustc_target/src/spec/base/windows_msvc.rs).

### Go

Actual source and binary sample: Go 1.23.2 `ed07b321aef7632f956ce991dd10fdd7e1abd827`. Pure Go embeds its runtime and GC, uses private ABIInternal for Go functions and ABI0 wrappers for assembly, and switches stacks between goroutines and the machine's system stack. Native platform ABI applies to external Windows calls, not all recovered guest functions. `runtime.main` starts system monitoring, runs runtime/package initialization in module dependency order, enables GC, invokes application main and exits the process. Panic/defer/recover and fatal runtime termination are separate flows. Shared/archive+cgo modes introduce additional initialization-thread and C bridge requirements; they are not covered by the measured CGO=0 executable.

Key architectural requirements:

1. **Guest stack and PC identity:** `newstack`/`copystack`, GC stack maps, `pclntab`, `findfunctab`, frame metadata and return-PC lookup must describe the guest's frames consistently. Preserving function bytes while letting a host stack become the authoritative language stack is insufficient. Source: [stack.go](https://github.com/golang/go/blob/ed07b321aef7632f956ce991dd10fdd7e1abd827/src/runtime/stack.go), [ABI specification](https://github.com/golang/go/blob/ed07b321aef7632f956ce991dd10fdd7e1abd827/src/cmd/compile/abi-internal.md), [symtab.go](https://github.com/golang/go/blob/ed07b321aef7632f956ce991dd10fdd7e1abd827/src/runtime/symtab.go).
2. **Context-driven resumption:** `preemptM` uses `SuspendThread`, `GetThreadContext`, pushes a guest return PC, changes SP/IP to `asyncPreempt`, uses `SetThreadContext`, then resumes. Cooperative quiescence is not equivalent to this behavior. EXEC state reconstruction/resumption is a separate long-term capability. Source: [os_windows.go](https://github.com/golang/go/blob/ed07b321aef7632f956ce991dd10fdd7e1abd827/src/runtime/os_windows.go).
3. **Fault dispatch:** vectored exception/continue handlers convert Windows exceptions to Go runtime handling. Handler registration, guest context data and continuation semantics belong below the preserved language runtime. Source: [signal_windows.go](https://github.com/golang/go/blob/ed07b321aef7632f956ce991dd10fdd7e1abd827/src/runtime/signal_windows.go).
4. **AOT-compatible callback opportunity:** `compileCallback` registers closures/ABI descriptions in a table and returns a slot in precompiled `callbackasm`, rather than generating fresh executable bytes. Rooting the slot table and resolving slot addresses could fit AOT. This is source-supported opportunity, not implemented Forge support. Source: [syscall_windows.go](https://github.com/golang/go/blob/ed07b321aef7632f956ce991dd10fdd7e1abd827/src/runtime/syscall_windows.go).
5. **Preserve policy ownership:** scheduler, GC, heap policies and goroutine state remain in the original runtime. Forge supplies correct machine/platform contracts. Supporting Go is not a reason to reproduce its scheduler in Forge core. Source: [proc.go](https://github.com/golang/go/blob/ed07b321aef7632f956ce991dd10fdd7e1abd827/src/runtime/proc.go), plus the actual image's retained symbols/imports.

## Implications and proposed follow-ups

**Required architectural clarification now, implementation later:** distinguish machine instruction semantics, externally callable Win64 signatures and internal calling/execution conventions. Do not assume every recovered function obeys Win64 nonvolatile/argument rules, and do not redefine current admitted inputs silently. Any future broader ABI/call-state mechanism must be explicit and qualified, including recoverable guest registers/flags, stack/PC identity and continuation behavior. This is a general control-transfer contract; Go is the stress case, not a new core scheduler feature.

**Provider granularity:** C/UCRT API-set aliases should resolve to a coherent CRT instance; C++ exception/RTTI/allocation owners need compatible boundaries; Rust's `System` heap and Windows process heap are not automatically the CRT heap; Go owns its language heap/scheduler separately from Windows virtual-memory backing. More than one guest CRT instance can be legitimate. Make state identity explicit before substituting allocators, errno/TLS, FILE objects, environments, exit handlers or unwinding families.

**Specialization roots:** include PE TLS callbacks, C init tables, C++ constructors and destructors, exported RTTI/data, exception personalities/metadata, failure paths, precompiled callback tables and dynamic symbol lookup. A short successful trace would miss many of these. Debug and source manifests materially help preserve roots; they do not remove the need to handle original stripped/runtime-embedded binaries conservatively.

Potential independent next task: preserve this three-family corpus, add a Windows reference run and pinned MSVC/Rust binary inputs, record original entry/init/failure paths and actual first Forge admission blockers without changing production gates. Acceptance: reproducible manifests, static inventories, Windows output/exit evidence where permitted, no main-entry replacement, source-to-binary version matches, explicit skipped/blocked cases. Risk: mistaken toolchain equivalence or proof-by-smoke-test.

Later foundation-dependent task: qualify Go guest stack/PC/TLS/context assumptions with tiny static probes before a whole Go program, preserving MEM/CONC/EXEC order. Acceptance: explicit capability matrix and rejection for unavailable context/resume/thread features. Risk: guest return-PC or stack-map disagreement leading to GC corruption, or silently presenting host-native execution state as guest state.
