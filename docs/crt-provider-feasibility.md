# Can Forge preserve the pinned Wine 8 MSVCRT for conventional startup?

**Defer this provider.** The original Debug `startup/argc` reaches both initializer tables, copies three arguments, registers two destructors, returns 42 and flushes three handles in Wine. Before the first initializer runs, the DLL has already created a private heap, allocated a dynamic TLS index, created a locale, established three CRT descriptors and pinned its module. Its code also reads the process heap and thread state directly through the TEB. Passing native services the right function names would leave those reads, the exported data cells and callbacks into the EXE unsatisfied.

Preserving the provider could reuse argument parsing, the CRT allocator policy, FILE operations and termination code across future programs. It would also inherit observable Wine differences and require a two-image AOT runtime before those savings could be tested. For this workload the smaller next experiment is a native math-error registration with a Windows reference and the original imported tail. That experiment is now implemented: all sixteen inputs bind the tail, and their next diagnostic is `KERNEL32.dll!DeleteCriticalSection` in `__mingw_TLScallback`. All sixteen original Forge comparisons remain incomplete. [Outcome](#outcome-of-the-registration-experiment)

## Inputs and provenance

| Artifact | Verified identity |
| --- | --- |
| Reference image | Docker **image config ID** `sha256:7a63784d0811417bcbc410e78069213ca252ce23455dc18f9d689329acd3b367`, `linux/amd64` on an aarch64 Docker host. The checkout-derived tag ends in `92762176b3ea81928154e72392e4740ff3e02d2bbc492d1ca0ef967506014666`. The Dockerfile separately pins its Debian base and the 2025-02-24 bookworm snapshot. |
| Installed implementation | `wine64` and `libwine:amd64` both report source `wine 8.0~repack-4`. Child loader trace maps `C:\windows\system32\msvcrt.dll` builtin at `0x228280000`. The prefix copy and `libwine`’s `/usr/lib/x86_64-linux-gnu/wine/x86_64-windows/msvcrt.dll` are byte-identical. `WINEDLLOVERRIDES=mscoree,mshtml=`. |
| PE identity | SHA-256 `3e11c9af5a4b04da3e6b6626f181233a583ce173ce74910da4aad9742fcb585f`, **3,555,311 bytes**. AMD64 `0x8664` PE32+ DLL, 20 sections, preferred base `0x228280000`, `SizeOfImage=0x337000` (3,371,008 bytes), entry RVA `0x6b330`. COFF timestamp `0x63f14e2b`, optional-header checksum `0x3718d3`, linker 2.39. Wine CRT version resource 7.0.2600.2180. COFF symbols and DWARF are present. The debug directory is empty, so there is no CodeView/PDB identifier there. |
| Primary workload | Producer Debug `crt_argc.exe`, 115,537 bytes, SHA-256 `e2192c63caae30f8dfe5697c3bec3888abcb7831cd7fe33a0f07c09309b0bfb6`. Manifest SHA-256 `89d925964910b28cc60abea4f01180705dd0101c29cd264678b75839a9800dfe`. Arguments `"hello world"` and `forge`. |
| Structural cross-check | Producer Release `crt_argc.exe`, 115,357 bytes, SHA-256 `d21038a0b109685d0946014d2a1982a7464bcec35565996f42db000449233aaa`. Same manifest, ordinary import names and four imported CRT cells. The application entry moves from RVA `0x1530` to `0x2740`. Both canonical Wine captures returned 42 with zero bytes on either stream. |

The source revision for this audit is Debian's repacked original **plus the applied quilt series** identified by the three SHA-256 values in [Reproduction](#reproduction). The package changelog timestamp matches the PE timestamp. Two applied patches touch `dlls/msvcrt` directly. `warnings/parentheses.patch` changes ARM64 FP-control code in `math.c`. `warnings/uninitialized-variables.patch` initializes a local pointer in `misc.c`’s small sort. Neither hunk implements the AMD64 setter or the attach wrapper. Packaging also changes build flags, component install paths and the NTDLL version string. This is source-package correspondence corroborated by binary symbols, instructions and DWARF. A bit-identical rebuild was not performed. [Debian source descriptor](https://deb.debian.org/debian/pool/main/w/wine/wine_8.0~repack-4.dsc) · [Debian series](https://sources.debian.org/patches/wine/8.0~repack-4/) · [Pinned environment](../tests/differential/toolchain/Dockerfile)

The earlier Wine 10 investigation traced the dependencies of individual native source files. Its conclusions about TEB state, loader identity, handle ownership and Unix/server boundaries apply here. The Wine 8 wrapper, dynamic TLS, private imports, delay thunks and actual EXE callbacks below come from this binary and its matching sources. [Wine 10 investigation](runtime-architecture.md#wine-source-investigation) · [Workload and Windows comparisons](../tests/differential/fixtures/startup/README.md)

## Binding inventory

The [binding inventory](research/wine8-msvcrt-bindings.tsv) records every provider import slot, export name and ordinal, RVA, section or forwarding destination. **Metadata** establishes the names, slots and addresses. **Instructions and matching source** establish the roles. The PE format supplies no general function/data tag on an import. All ordinary imports resolve to code in the pinned boundary DLL export tables, directly or via forwarders. All 44 local data exports have matching `extern` entries in `msvcrt.spec`. Equal RVAs across different ordinals retain separate rows.

| Binding surface | Result |
| --- | --- |
| Provider ordinary imports | 137 KERNEL32 and 16 NTDLL, all by name, zero data imports and zero ordinal imports. Ten KERNEL32 entries forward to NTDLL in this build, including `HeapAlloc → RtlAllocateHeap`, `InitializeCriticalSection → RtlInitializeCriticalSection` and `ResolveDelayLoadedAPI → LdrResolveDelayLoadedAPI`. The other 127 have local code RVAs in KERNEL32. A local thunk can still call KernelBase. |
| Provider delay binding | PE delay directory RVA and size are both zero. Wine emitted two RVA-based descriptors in writable `.data`. At `0x6d7e8`, ADVAPI32 names `SystemFunction036` (slot `0x96558`, used by `rand_s`). At `0x6d818`, USER32 names `GetActiveWindow` and `MessageBoxIndirectW` (slots `0x96a48/0x96a50`, fatal/assertion GUI routes). The three initial thunk RVAs are `0x6bf50/60/70`. Thunks load the slot and descriptor, call `__delayLoadHelper2` and jump to the returned address. That helper passes the image base and failure hook to `ResolveDelayLoadedAPI`. Both conditional dependencies have real target exports in the pinned images. |
| Provider exports | 1,185 occupied, named ordinals, 1–1,185. Of these, 1,122 designate local code, 15 designate named Wine stub entries in `.text`, 44 designate data (16 `.data` and 28 `.bss`), and four forward. The primary CRT functions have concrete bodies and the four primary data imports resolve to actual storage. |
| Provider forwarders | Ordinal 58 `__C_specific_handler → ntdll.__C_specific_handler`, 114 `__threadhandle → kernel32.GetCurrentThread`, 115 `__threadid → kernel32.GetCurrentThreadId`, 304 `_getdrives → kernel32.GetLogicalDrives`. All four destinations have code RVAs in the named Wine 8 images. Neither selected image imports an API-set name. The provider’s audited forwarder chains introduce none. Wine loading its API-set schema is a separate loader observation. |
| Original EXE | 12 ordinary KERNEL32 and 24 ordinary MSVCRT imports in each configuration, all by name. The four data slots target `__initenv` (DLL RVA `0x86030`), `_acmdln` (`0x86050`), `_commode` (`0x86090`), `_fmode` (`0x8608c`). The remaining twenty MSVCRT imports target code. The linked startup inventory lists every name. At the audited head the catalogue flags identified **27/36** names, including `VirtualQuery`. The nine missing were the four critical-section lifecycle functions, `TlsGetValue`, `__C_specific_handler`, `__setusermatherr`, `fprintf` and `signal`. The registration experiment adds `__setusermatherr`, giving 28/36. |

The original sixteen inputs add `strcmp` for the argv checks, `puts` for the output case, and `GetStdHandle`, `WriteFile` and `ExitProcess` for the cleanup markers. The remaining fixture-specific differences include arguments, constructors and application data. These deltas come from the original load inventories in both configurations. [EXE import list and fixture descriptions](../tests/differential/fixtures/startup/README.md#startup-inventory)

**Admission consequence.** Forge validates all ordinary eager slots before publication, including imports on inactive paths. Of the DLL’s 153 ordinary names, eight match current native catalogue entries: `ExitProcess`, `GetCommandLineA/W`, `GetStartupInfoA`, `GetStdHandle`, `Sleep`, `VirtualProtect` and `WriteFile`. A name match still needs its specific argument and lifetime contract checked. There are 145 additional ordinary names before considering conditional lookup. Forge rejects a standard delayed descriptor at executable admission. Wine’s code-backed descriptors instead require preserving first-use resolution, patched slot identity, return/tail semantics and failure behavior if reached. Changing eager binding would change when an unknown import fails, whether a process can start, and which addresses guest code can read. This assessment keeps the existing rule. [Admission](../compiler/src/lift/executable.cpp) · [Catalogue](../runtime/include/forge/service_signature.h)

## Initialization, execution and lifetime

**Observed** below means a Wine child with this producer hash. The canonical capture and the loader/CRT diagnostic run use the repository capture parent. A separate direct Wine relay run identifies individual imported calls. Tracing alters the debug channel and can change which logging helpers execute. **Binary** identifies a site or a path the instructions permit. **Source** gives the contract or branch meaning at the pinned Debian revision. **Inference** and **unresolved** identify where those forms of evidence stop. RVAs belong to the DLL unless explicitly marked EXE.

### Before the EXE entry

1. **Binary and observed.** Wine attaches NTDLL, KernelBase, KERNEL32 and MSVCRT. The loader calls `DllMainCRTStartup` at `0x6b330`. Its entire body reserves 40 stack bytes, calls `DllMain` at `0x2a3c0`, restores RSP and returns the result. It runs no separate XI/XC constructor sweep. The DLL has no PE TLS template, index cell or callback directory, and no `.CRT` section. The **EXE** has an eight-byte template, index RVA `0x708c` and callback array `0x9038`. Wine allocates its static TLS slot; EXE callback RVAs `0x1690` then `0x1660` require loader dispatch before entry. This is distinct from the DLL’s runtime `TlsAlloc`.
2. **Binary and source.** DLL process attach first initializes image-relative C++ RTTI (`0xca10`, including XMM6/XMM7 saves, packed operations and writes into DLL data). `msvcrt_init_heap` calls `HeapCreate(0,0,0)` at `0x263eb` and stores its handle at `0x86db0`. `TlsAlloc` at `0x2a680` selects a process-wide dynamic index. `msvcrt_init_mt_locks` initializes the lock-table lock. After `InitializeCriticalSection` the generated code follows `crit.DebugInfo` and writes its spare field. An opaque host mutex alone cannot satisfy that dereference. Subsequent locks initialize lazily and permit recursion.
3. **Binary, source and observed.** Locale init creates the C locale under lock, publishes ctype/codepage state, then selects an ANSI multibyte codepage. The math initializer queries guest processor feature 10 (SSE2). I/O init at `0x19890` reads `STARTUPINFOA` and its optional inherited descriptor block, acquires three descriptors and classifies handles with `GetFileType`. It maintains fd locks and initializes the guest `_iob` objects. The relay also records `SetStdHandle`. CRT debug output lists three handles. These obligations apply even though `argc` prints nothing.
4. **Binary, source and observed.** `msvcrt_init_args` at `0xeb70` duplicates both command lines, parses the wide command line, converts to the active code page, queries OS version and module paths, and builds separate A/W environment snapshots. It reads the process heap through `GS:[0x30] → TEB+0x60 → PEB+0x30` at `0xebd8–0xebf3`. Signal init registers guest handler RVA `0x14840` with `SetConsoleCtrlHandler`. `LdrAddRefDll(PIN, hinst)` at `0x2a6c2` prevents ordinary unloading because the CRT cannot repeat file-handle setup. `NtQuerySystemTime` initializes the clock origin. The capture child logged argc 3, the module pin and successful attach.
5. **Failure and rollback, binary and source.** A failed private heap creation returns FALSE. Exhausted TLS indices destroy the new heap and fail attach. Failed locale creation frees locks and the current thread’s TLS allocation and destroys the heap. That branch has no explicit `TlsFree(index)` call. The reporting and cleanup obligations of an aborted process still belong to the loader. A later lazy per-thread allocation or `TlsSetValue` failure takes `_amsg_exit(_RT_THREAD)`. Some initializers return void and handle failures internally. No forced failure was measured. [DLL attach and detach](https://sources.debian.org/src/wine/8.0~repack-4/dlls/msvcrt/main.c/) · [Arguments](https://sources.debian.org/src/wine/8.0~repack-4/dlls/msvcrt/data.c/) · [Threads](https://sources.debian.org/src/wine/8.0~repack-4/dlls/msvcrt/thread.c/)

### From argument preparation to application return

| Step | Evidence on Debug `startup/argc` |
| --- | --- |
| EXE startup and guest callbacks | **Observed and binary.** `mainCRTStartup` at EXE `0x14d0` enters `__tmainCRTStartup` at `0x1180`. Startup takes its lock. DLL `_initterm` (`0xf740`) scans EXE qwords, skips nulls and calls through RAX (`0xf788/0xf7c0`). In observed order, EXE `0x1494` supplies `[0x9018,0x9028)` → `pre_c_init` at `0x1010`, then `0x142a` supplies `[0x9000,0x9010)` → `pre_cpp_init` at `0x1130`. The DLL reads another image’s table and the EXE callback returns into the DLL on the same guest stack. |
| Math-error registration | **Binary and observed distinction.** EXE `0x10a3` compares the writable `_MINGW_INSTALL_DEBUG_MATHERR` DWORD at `0x3040` with 1. In both producer files it starts at `0xffffffff`. The observed relay includes `__set_app_type(1)` and no setter call. If taken, EXE `0x10ff` passes EXE `_matherr` (`0x1730`), saves it in `stUserMathErr` and tails at `0x1dc7` (Release `0x1d97`) through IAT `0x81f8`. DLL ordinal 112 stores RCX at `0x87a38`. On a later math error, DLL `0x2b40c` can call the stored guest VA with a guest exception structure and consume its result. This registration path is an eager-binding and recovery obligation. |
| Argument and environment writes | **Observed and source.** EXE `pre_cpp_init` calls ordinal 94, DLL `0xf600`, with three writable EXE output cells, wildcard flag zero and a pointer to the initialized new-mode DWORD at EXE `0x7018`. Wine builds the narrow argv block on the process heap, publishes argc/argv/initial envp, and applies the requested new mode. The wildcard branch can enumerate files. This run took the non-expanding path. |
| Application | **Observed imported calls and binary local flow.** EXE runs its TLS initializer, pseudo-relocator, top-level filter registration and FP reset, then consults the command-line cell. Relay shows `malloc(32)` for four pointers and three sequences of `strlen`, `malloc` and `memcpy` for the executable name, `hello world` and `forge`. EXE `0x1383` calls `__main`, startup writes the environment through the imported cell, and `0x13a9` calls application RVA `0x1530`. The application returns 42 for argc 3. |

**Windows reference.** The primary supplies a valid fifth argument. For the separate argv-length PE, null yields `0xc0000005` on the recorded Windows Server 2022 system. Wine 8 accepts null and the earlier Forge probe did too. Use the initialized zero-DWORD length variant for cross-platform comparisons. Wine 8 also stores the integer supplied to `__set_app_type`, while the recorded Windows DLL derives its selection from the main PE subsystem when available. The 42/empty-stream primary results reported here are Wine observations. [Argv and application-type evidence](../tests/differential/fixtures/startup/README.md)

### Exit, detach and exceptions

* **Observed and binary.** The primary registers EXE `__gcc_deregister_frame` (`0x1520`), then `__do_global_dtors` (`0x1580`) via DLL `_onexit` (`0x17cd0`). Ordinary return takes EXE `0x14a8` → DLL `exit(42)` at `0x17e70`. Its `_cexit` takes lock 13. A conditional TLS atexit callback is read from DLL `0x86188`. The table is detached under its own critical section, walked backwards through `call rax` at `0x17c6e` and freed. The EXE destructors can themselves call indirect targets. Registration order was observed; the reverse traversal and optional TLS call are instruction evidence.
* **Observed and conditional.** `exit` asks `GetModuleHandleW(L"mscoree")` and Wine returns null in this child. If present, the DLL resolves `CorExitProcess` by name and calls it if non-null, then reaches `ExitProcess` if control returns. Other CRT exports can load arbitrary DLL names and resolve names or ordinals. Guest module handles, guest function addresses and lookup failures are observable. A constant-null resolver would break other process states.
* **Observed and source.** On normal process exit the loader called DLL process detach with reserved argument 1. Its first cleanup call was `msvcrt_free_io`. Wine logged three flushed handles and zero handles closed by `_fcloseall`. After I/O retirement, nonzero reserved skips the explicit-unload tail. With null reserved that tail also retires popen, locks, console state, arguments, signals, thread data, TLS index, locale and private heap. Thread attach does no work in this build. Thread detach frees current-thread buffers and optionally locale data, then frees the thread block on the process heap. Ordinary module unloading is limited by the attach-time pin.
* **Observed Windows difference.** With cleanup callback B registering C, recorded Windows output is `BCAAM` and Wine produces `BAAMC`. If B registers C and calls `exit(67)`, the two produce `BCAA` and `BC`. Both preserve normal duplicate-callback order in the simpler probe. Translated Wine would inherit this difference even with correct cross-image calls. [Windows and Wine records](../tests/differential/fixtures/startup/termination/README.md)
* **Binary and unresolved.** LLVM decodes 1,493 provider AMD64 runtime-function rows, all with unwind flags zero. The DLL still exports exception handlers, forwards `__C_specific_handler` and imports frame lookup, `RtlUnwind` and `RtlUnwindEx`. In the primary EXE, the reachable entry scope covers `[0x14d4,0x14e7)` with filter `0x1dd0` and continuation `0x14e7` (Release filter `0x1da0`). A fault inside the DLL may need to walk into this EXE frame. Forge can report the scope and preserve a terminal fault. Delivering the guest context, invoking a filter, unwinding cleanups and resuming are separate obligations. The normal trace exercises no exception dispatch. [Publication gate](program-architecture.md#exception-scopes-at-the-pe-entry)

## Guest and native boundary

In the assessed composition the **EXE and this one MSVCRT would be preserved guest images**. The boundary is the function or data contract visible to those images. Forge would own Windows services beneath it. None of the other Wine DLLs is proposed as guest code.

| Module or interface | Role, required behavior and state |
| --- | --- |
| KERNEL32 and KernelBase | **Existing and missing native services.** Reuse managed command lines, startup info, standard-handle identity, checked `WriteFile` and bounded memory protection where their contracts fit. Add distinct process/private heap handles, TLS slots, critical sections with guest-readable debug storage, standard-handle updates/file type, code-page and locale conversion, process version and module paths, process environment blocks and console control registration. KernelBase appeared in the child load order. Its internal exports need no separate Forge image when a native service fully satisfies the requested KERNEL32 identity. |
| NTDLL | **Missing native services/shared mechanisms.** Pin an actual guest module for `LdrAddRefDll`. `NtQuerySystemTime` writes a Windows system-time value to guest memory. On other paths `NtQueryInformationFile` needs handle identity, information class, guest output and NT status; the RTL bitmap family manipulates guest buffers for scanning; `RtlTimeToSecondsSince1970` converts timestamps. `RtlPcToFileHeader` and `RtlLookupFunctionEntry` need per-image maps and unwind tables. `RtlUnwind/Ex` need a guest context, stack, frame targets and continuation. These contracts stop at the native boundary. |
| Wine-private NTDLL debug functions | **Missing provider-specific interface.** The four eager names are `__wine_dbg_get_channel_flags`, `__wine_dbg_header`, `__wine_dbg_output` and `__wine_dbg_strdup`. In Wine 8 the PE implementation reads options relative to the PEB, may update guest channel flags, and uses per-thread string/output buffers. `strdup` returns a pointer into rotating temporary storage. Output can cross `__wine_dbg_write` to Unix `write(2,…)`. An adapter would need checked guest strings, a guest-addressable return, thread lifetime and defined diagnostic semantics. `WINEDEBUG=-all` is a reference configuration, not a binding contract. [Wine 8 PE debug interface](https://sources.debian.org/src/wine/8.0~repack-4/dlls/ntdll/thread.c/) · [Unix output](https://sources.debian.org/src/wine/8.0~repack-4/dlls/ntdll/unix/debug.c/)
| ADVAPI32, USER32 and optional mscoree | **Conditional/missing.** The first two supply random bytes and GUI/fatal reporting through the three Wine delay slots. mscoree supplies an optional managed-exit callback by dynamic lookup. No positive lookup of these targets was observed in the primary child. Open-ended lookups from other exported APIs remain unresolved. |
| Host and server | The PE has no ELF, Unix library or `__wine_unix_call` ordinary import. Its Win32 file, console, synchronization and module calls assume Wine has initialized a Windows process. For example Wine 8’s `GetFileType` queries the underlying device, and its file implementation uses Unix descriptors and server-managed handles. The trace does not attribute a particular server request to each CRT call. Forge could satisfy selected contracts with its Win32 handle table, Darwin descriptor operations and core thread/address-space mechanisms. A host fd, pthread ID or host pointer cannot be returned as the guest value that this PE dereferences. [Wine 8 file boundary](https://sources.debian.org/src/wine/8.0~repack-4/dlls/kernelbase/file.c/) · [Current Forge ownership](runtime-architecture.md#resource-ownership-and-borrowing)

### State ownership if composed

| State | Authoritative owner and transition |
| --- | --- |
| Arguments and environment | Win32 supplies process input, A/W command-line and environment-block services. Guest CRT owns parsing, converted vectors, mutable snapshots and the exported `__initenv/_acmdln/_commode/_fmode` cells. Bind EXE slots directly to those DLL VAs. The EXE owns its duplicated argv references. Retire the native CRT argument builder and synthetic data cells for this process. |
| Allocation | Native Win32 would own process and private heap identities, allocation membership and matching `HeapAlloc/ReAlloc/Free/Destroy`. Core owns reservations, checked backing and retirement. Guest CRT owns its `heap` and optional small-block-heap handles, thresholds, new mode and allocator policy. Its `malloc/calloc/realloc/free` family must move together. Process-heap argv/TLS blocks and allocations from the CRT private heap have different owners even within this one DLL. |
| Error and locale state | Guest CRT owns `thread_data_t`, errno/doserrno, locale pointers and conversion state. DLL `_errno` calls `msvcrt_get_thread_data` then returns block+`0x10`. On first use the DLL requests `0x4f8` zeroed process-heap bytes, installs the block with `TlsSetValue` and initializes it. Win32 owns last error and must expose one coherent TEB DWORD for both API and direct guest access. Native CRT errno storage cannot also serve this process. |
| Standard streams | DLL owns its `_iob` FILE array, buffers, `__pioinfo` fd table, locks, text translation, flushing and close policy. Move `__iob_func`, `fwrite`, `puts`, formatted output and CRT exit-time flushing together. Win32 owns guest HANDLEs and replacements; Darwin owns duplicated host descriptors. Core backs the guest structures. Feeding the DLL’s FILE to Forge’s native CRT writer would mix incompatible state. |
| Termination and callbacks | DLL owns registrations, order, the optional TLS atexit function, math handler, and callbacks that can recursively register or exit. The EXE owns its destructor list. Native composition must dispatch admitted guest addresses and sequence loader detach before retiring mappings and publishing the final process result. Retire the native CRT registry for this configuration. A direct Win32 `ExitProcess` bypasses CRT atexit callbacks and still needs loader detach. |
| Threads and TLS | Core owns the managed thread, its stack and backing lifetime. Windows compatibility must own the TEB/PEB contents, Windows thread identity, static TLS and dynamic slot semantics. CRT owns its index and per-thread payload. Binary `0x55acf–0x55b45` reads TEB+`0x68` (last error), +`0x60` (PEB) and +`0x48` (thread ID). Forge currently backs selected NT_TIB fields. Thread detach must run while its slots and heaps are still valid. |
| Modules and exceptions | Core needs per-occurrence reservations/backing for both images. Windows compatibility owns HMODULE identity, export tables, pins and resolution. Compiler owns AOT entry and unwind metadata keyed by image and RVA. Guest CRT/EXE own handler code. A shared dispatcher would own fault PC, guest context, frame traversal and resume/unwind. A host function pointer or a synthetic native-service VA cannot stand in for another image’s translated entry. |

Stateless native byte operations such as `strlen` or `memcpy` could be considered independently if checked access covered both images and dynamic allocations, and all callers observed the same export identity. Direct internal DLL calls still select guest bodies. Keeping the CRT allocation, FILE, errno or exit adapters independently would split the observable state. Compiling Wine’s `data.c` or `file.c` as Mach-O would still require Windows-width layouts, guest-memory access, thread identity, callbacks and the ownership transfer above. This audit selects no source files for distribution.

### Forge capability and retention

| Capability | Assessment at the audited head |
| --- | --- |
| Original EXE inspection, recovery and native service boundary | **Present** for enumerating imports/exports, same-image imported tails, proven callback tables, and checked service data in supported mappings. **Present** for process-local math-error handler registration through the existing catalogue. The handler is retained as an opaque value and never called. |
| Multiple images and import binding | **Architectural gap.** Forge inspects this DLL and reports its 1,493 unwind-backed ranges. Function lifting at `0x6b330`, `0x2bf90`, `0xf600`, `0xf740`, `0x17e70` and `0x263e0` fails with `ENTRY_DLL`. A second, independently lifted entry would duplicate storage. Both images need shared process identity, separately relocated ranges, stable code/data exports and forwarder/dynamic resolver ownership. |
| Registers, stack and indirect targets | **Present** for admitted same-image guest calls with a common register state and checked return slots. **Architectural gap** for EXE → DLL → EXE initializer/exit callback round trips, arbitrary returned function pointers and cross-image recursion. Preserve Win64 stack arguments, home space, nonvolatile registers and terminal transfers across each boundary. DLL attach’s packed XMM RTTI writes and delay helper’s `jmp rax` are concrete recovery obligations. DLL admission currently stops before decoding them. |
| Memory and backing | **Present** for checked reads/writes, lifetimes and conservative data selection in a registered image, stack or managed heap. **Architectural gap** for selecting backing by image identity, sharing imported cells, a process heap named by the PEB, and TEB/critical-section fields read directly by guest code. **Bounded extensions** include reporting file type for existing managed handles and deriving time from a native clock under a defined Win32 contract. |
| DLL attach, TLS and resource retirement | **Architectural gap** for ordered process attach, failed registration/rollback, static EXE TLS plus dynamic CRT slots, pin lifetime and detach with live buffers. The current managed one-image lifecycle and terminal `ExitProcess` operation supply building blocks. |
| Exception publication | **Present** for reporting the EXE’s protected range and rejecting publication with a reachable language handler. **Architectural gap** for cross-image Windows exception dispatch, frame lookup, nested callbacks and resume. AOT must establish every admitted target, including loader/lifetime roots, before native publication. |
| Whole-provider reachability | **Unresolved.** Heap failure/new-handler dispatch, signal callbacks, delayed failure hooks, dynamically returned addresses and destructor lists can depend on guest writes or native callback delivery. Neither the relay nor the function table defines a closed AOT graph. |

**Measured sizes.** `.text` has 438,240 virtual bytes (438,272 raw). The five writable sections total 25,948 virtual bytes including zero-fill. Non-executable readable sections occupy 2,920,448 raw bytes, of which 2,740,224 are discardable DWARF. Applying Forge’s current unknown-input section predicate to the DLL leaves ten readable, non-executable, non-discardable sections with a combined 157,243 virtual bytes and 149,979 initialized bytes before headers, protected slots and backing selection. This is a section calculation on the PE. The provider has 268 DIR64 relocations plus four padding entries. Forge’s one-image limits are 32 MiB of initialized data and 256 MiB of writable extent, with separate 32 MiB immutable extent and 8 MiB whole executable-section limits. The DLL file alone is smaller than the initialized-data budget. Selecting sections for unknown input pointers can nevertheless retain far more than the four EXE data cells. A future aggregate multi-image budget, instruction retention, native output size and speed are unmeasured. [Backing selection and limits](program-architecture.md#pe-image-memory) · [Managed service data addresses](runtime-architecture.md#managed-service-data-addresses)

**Pruning evidence.** Forge already proves the empty MinGW pseudo-relocation range on all sixteen EXEs. For the DLL, the 14-byte entry wrapper proves there is no extra constructor loop in that wrapper; the empty TLS directory proves no loader-provided DLL TLS callbacks. For the specific `PROCESS_ATTACH` reason, other `DllMain` switch arms cannot execute on that invocation. They remain separate lifetime roots. The writable math flag, wildcard flag at a public export, logging flags, allocation failures and non-null mscoree lookup are only candidates for further proof. The observed absence of a call supplies neither an eager-binding exemption nor a retained-code percentage.

## Reproduction

Run from the Forge root with the prepared fixture images, producer exports and local Forge CLI. `B` below is the LLVM tools directory (23.1.5 in this run). Use a new ignored directory for a repeat. A rebuilt reference image can have a different config ID; record it and verify the provider and both EXE hashes before applying the findings.

```sh
E=build/differential/crt-provider
B=build/tools/llvm-23.1.5/bin
mkdir -p "$E/boundary"
ref=$(python3 -B tests/differential/fixture_images.py --id reference)
docker image inspect --format '{{.Id}} {{.Os}}/{{.Architecture}}' "$ref"
run_ref() {
    docker run --rm --pull never --platform linux/amd64 --network none --cap-drop ALL \
        --security-opt no-new-privileges "$@"
}
pkg=/usr/lib/x86_64-linux-gnu/wine/x86_64-windows
prefix=/home/runner/prefix/drive_c/windows/system32
run_ref --read-only --entrypoint dpkg-query "$ref" -W \
    '-f=${binary:Package} ${Version} ${source:Package} ${source:Version}\n' wine64 libwine
run_ref --read-only --entrypoint dpkg-query "$ref" -S "$pkg/msvcrt.dll"
run_ref --read-only --entrypoint sha256sum "$ref" "$pkg/msvcrt.dll" "$prefix/msvcrt.dll"
run_ref --read-only --entrypoint cat "$ref" "$pkg/msvcrt.dll" > "$E/msvcrt.dll"
run_ref --read-only --entrypoint cat "$ref" "$prefix/msvcrt.dll" > "$E/prefix.dll"
cmp "$E/msvcrt.dll" "$E/prefix.dll"
run_ref --read-only --entrypoint tar "$ref" -C "$pkg" -cf - \
    kernel32.dll ntdll.dll advapi32.dll user32.dll | tar -xf - -C "$E/boundary"
for cfg in debug release; do
    (cd "build/fixtures/windows-x64/$cfg" && grep '  crt_argc.exe$' SHA256SUMS | shasum -a 256 -c -)
    build/dev/forge inspect "build/fixtures/windows-x64/$cfg/crt_argc.exe" --format json > "$E/$cfg.json"
    "$B/llvm-objdump" -d -s --x86-asm-syntax=intel "build/fixtures/windows-x64/$cfg/crt_argc.exe" > "$E/$cfg.dis"
    ./tools/run-windows-references.sh --config "$cfg" --fixture startup/argc
done
shasum -a 256 "$E/msvcrt.dll" tests/differential/manifests/startup/argc.json
```

The EXE-only inspection can report an unresolved DLL search path. That diagnostic describes local inspection. The child trace establishes Wine’s selection. If the producer exports or reference image are absent, use the repository’s [fixture provisioning and build commands](../tests/differential/fixtures/startup/README.md#reproduce).

```sh
build/dev/forge inspect "$E/msvcrt.dll" --format json > "$E/provider.json"
build/dev/forge analyze "$E/msvcrt.dll" --functions --format json > "$E/ranges.json"
for dll in "$E"/boundary/*.dll; do
    build/dev/forge inspect "$dll" --format json > "$E/$(basename "$dll").json"
done
python3 -B tests/differential/reference/crt_provider_inventory.py "$E/msvcrt.dll" \
    --nm "$B/llvm-nm" > "$E/bindings.tsv"
cmp docs/research/wine8-msvcrt-bindings.tsv "$E/bindings.tsv"
awk -F '\t' 'NR>1 {n[$1 " " $6]++} END {for (k in n) print k, n[k]}' "$E/bindings.tsv" | sort
run_ref --read-only --entrypoint x86_64-w64-mingw32-objdump "$ref" -p "$pkg/msvcrt.dll" > "$E/gnu.txt"
"$B/llvm-readobj" --file-headers --sections --coff-resources --coff-debug-directory --unwind "$E/msvcrt.dll" > "$E/headers.txt"
"$B/llvm-objdump" -d --x86-asm-syntax=intel --print-imm-hex "$E/msvcrt.dll" > "$E/provider.dis"
for rva in 0x6b330 0x2bf90 0xf600 0xf740 0x17e70 0x263e0; do
    build/dev/forge lift "$E/msvcrt.dll" --rva "$rva" --output "$E/$rva.ll" \
        --diagnostics-format json 2> "$E/$rva.json" && exit 1
    jq -e '.code == "ENTRY_DLL"' "$E/$rva.json" || exit 1
done
```

The TSV checksum is `0621e2a8e502d24dda51752b661108f267be8da3dd86940c67afdc8ec35908c7`. Repeating the generation from the prefix file produced identical bytes. MinGW objdump 2.40 independently agreed on every ordinary import name in order and every export name/ordinal and forwarder. To check the Wine delay rows, inspect `__wine_import_{advapi32,user32}_desc` with `llvm-nm` and the three entry thunks in `provider.dis`. To check direct import kinds and forwarding, join the provider’s import names to the corresponding boundary `.modules[0].exports` by exact name, follow each `forwarder` to its destination and locate the terminal RVA in that PE’s section table. Stop at the exported code entry.

For source reproduction, extract in a fresh directory. Verify the descriptor and both archives before applying the series. The module’s simulated Microsoft file version and upstream tag alone do not identify these Debian inputs.

```sh
mkdir -p "$E/source"
(
    set -e
    cd "$E/source"
    pool=https://deb.debian.org/debian/pool/main/w/wine
    for f in wine_8.0~repack-4.dsc wine_8.0~repack.orig.tar.xz wine_8.0~repack-4.debian.tar.xz; do
        curl -fsSL "$pool/$f" -o "$f"
    done
    shasum -a 256 -c - <<'HASHES'
52b09c35e1fd982e7b9c3626e7a5653deb32a261499661e2fc3990abf1ed076b  wine_8.0~repack-4.dsc
537c6889647a528ee9092b109e65b0fde288ba55d535044907cf168ca6f6e745  wine_8.0~repack.orig.tar.xz
caee4ff2551315abcee7e9db74c6bc4ad6c34b37e1a36fb667718f169a60c81a  wine_8.0~repack-4.debian.tar.xz
HASHES
    tar -xJf wine_8.0~repack.orig.tar.xz
    tar -xJf wine_8.0~repack-4.debian.tar.xz debian/patches debian/changelog
    cd wine-8.0
    while IFS= read -r patch_name; do
        test -z "$patch_name" || patch -s -p1 -i "../debian/patches/$patch_name"
    done < ../debian/patches/series
)
```

Run the unmodified capture parent with loader/CRT diagnostics. Select the child thread that actually loads `crt_argc.exe`. Wine also starts helpers and the capture parent has its own CRT registrations. The framed result decodes to `42, b'', b''`. Use the direct launch for relay instrumentation: with verbose relay enabled the capture parent also produced a loader-readiness failure in this audit. Its partial relay output is excluded.

```sh
mount="$PWD/build/fixtures/windows-x64/debug/crt_argc.exe:/input/crt_argc.exe:ro"
run_ref -v "$mount" -e WINEDEBUG=+loaddll,+module,+msvcrt "$ref" \
    crt_argc.exe 'hello world' forge > "$E/capture.frame" 2> "$E/capture.trace"
PYTHONPATH=tests/differential/reference python3 -B -c \
    'from pathlib import Path; from protocol import decode; import sys; print(decode(Path(sys.argv[1]).read_bytes()))' "$E/capture.frame"
awk -F: '/loaddll:build_module Loaded .*crt_argc.exe/ {child=$1} child && $1==child' \
    "$E/capture.trace" > "$E/child.trace"
run_ref -v "$mount" -e WINEDEBUG=+loaddll,+relay --entrypoint /bin/sh "$ref" -c \
    'cd "$WINEPREFIX/drive_c/work" && /usr/lib/wine/wine64 /input/crt_argc.exe "hello world" forge; test "$?" -eq 42' \
    > "$E/direct.stdout" 2> "$E/direct.trace"
awk -F: '/loaddll:build_module Loaded .*crt_argc.exe/ {child=$1} child && $1==child' \
    "$E/direct.trace" > "$E/child.relay"
```

For the executed boundary inventory, select `Call` lines in `child.relay` whose return PC falls in the DLL’s `.text` (`[0x228281000,0x2282ebfe0)` at this load address). Group by the callee spelling before the opening parenthesis. The audited run yielded **34 distinct relay names**. They included `HeapCreate`, `RtlAllocateHeap`, `HeapFree`, critical-section initialization/deletion, `TlsAlloc`, command-line/environment APIs, locale and encoding services, handle type/get/set, feature/version/module queries, `SetConsoleCtrlHandler`, `LdrAddRefDll`, `NtQuerySystemTime` and `ExitProcess`. Forwarded calls may carry the target DLL’s name. The child’s recorded Wine relay exclusions include critical-section entry/leave and `TlsGetValue/SetValue`. Those exclusions, inlined TEB reads, internal calls and tails with a different return origin explain why this list is a lower bound.

```sh
python3 - "$E/child.relay" <<'PY'
import collections, re, sys
calls = collections.Counter()
with open(sys.argv[1], errors="replace") as trace:
    for line in trace:
        match = re.match(r"^[0-9a-f]+:Call ([^(]+)\(.* ret=([0-9a-f]+)", line)
        if match and 0x228281000 <= int(match[2], 16) < 0x2282ebfe0:
            calls[match[1]] += 1
for name, count in sorted(calls.items()):
    print(count, name)
PY
```

Finally run `python3 -B tests/differential/startup.py` with the original sixteen publications. At the audited head status 1 was expected: each `result.json` showed a passing reference, failed recovery/translation at `msvcrt.dll!__setusermatherr` and no native execution/comparison. After the registration experiment the failure is at `KERNEL32.dll!DeleteCriticalSection`. Both primary diagnostics retain the entry exception scope. The audit rerun reproduced those outcomes for all sixteen inputs. Task 13.3 is open and 13.4 remains gated.

## Decision and next implementation experiment

**Defer the Wine 8 provider.** An isolated setter or string lift would bypass its stateful initialization. The smallest realistic guest-CRT run already needs multi-image binding, two heaps, TLS/TEB/PEB coherence, lock layouts, callback dispatch and ordered detach. Full startup additionally requires exception delivery. Even a technically successful translation would retain Wine’s termination semantics. The evidence gives no implementation-cost, speed or footprint advantage over extending Forge’s native compatibility services for this workload.

**Test one native binding next: `msvcrt.dll!__setusermatherr`.** Use a separate small AMD64 PE with the original wrapper’s store-and-tail shape and a known guest handler. On Windows Server 2022 first measure installing, replacing and clearing handlers, last error/errno around registration, and which handler a controlled CRT math-domain error actually calls. Use pinned Wine as a secondary reference. Keep the math operation in the reference oracle; the proposed Forge change is limited to registration. Store an opaque guest VA in the managed CRT process. The existing native test harness can inspect that state after translated tails, at a different guest base, and in two independent process occurrences. On retirement destroy it with its process. Any future invocation needs a separately admitted guest callback and the Windows exception-structure layout.

**Acceptance.** The translated fixture must return through the tail to its original continuation, preserve the caller’s stack and nonvolatile state, and match the measured registration-side effects. Tests must distinguish two different non-null VAs, clearing and isolation across processes. Rerun all sixteen unchanged producer binaries. Record whether recovery passes the exact tail and identify the next diagnostic, while preserving eager binding and exception publication. If Windows observations contradict the proposed state model, or moving this single binding requires general callback dispatch merely to register it, stop and report that result. Advancing one recovery diagnostic is the expected benefit. A completed native startup comparison is a separate result.

### Outcome of the registration experiment

Windows Server 2022 and pinned Wine 8 agree on the legacy setter. It stores, replaces, clears on null and reinstalls a handler. It preserves last error and errno and invokes no handler during registration. A subsequent `sqrt(-1.0)` calls only the handler installed at that point. Forge implements only the registration: one opaque guest VA owned by the managed CRT process, replaced by each accepted call and released with the occurrence. Math-error delivery is not implemented. [Contract and observations](runtime-architecture.md#legacy-msvcrt-math-error-handler-registration)

The rerun of the sixteen unchanged producer PEs kept every import descriptor, name and slot. The only catalogue classification that changed is the one for `__setusermatherr`. The empty pseudo-relocation proofs, initializer tables and other startup evidence are identical. Each input now passes the former tail, and its next diagnostic is the `DeleteCriticalSection` import call in `__mingw_TLScallback`. Native startup comparisons completed: 0/16. The Wine 8 provider decision remains **deferred**. Later recovery work has since moved the first failure. The linked matrix records the current one. [Updated startup matrix](../tests/differential/fixtures/startup/README.md#startup-comparison-results)
