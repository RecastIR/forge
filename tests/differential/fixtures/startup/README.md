# Conventional Windows C startup fixtures

These executables use the default console entry and startup objects of `x86_64-w64-mingw32-gcc-win32`. The repository pins the Win32-thread GCC package `12.2.0-14+25.2`, GNU ld 2.40 and MinGW-w64 10.0.0. The C11 fixture build uses `-O0 -g` for Debug and `-O2 -DNDEBUG` for Release. The linker options `-static -Wl,--no-insert-timestamp` retain the default MSVCRT DLL imports. The build checks that two clean builds of each configuration produce identical PE bytes. [Toolchain and complete build flags](../../README.md#build-and-inspect)

**Focused-PE digests.** The SHA-256 values quoted below for focused PEs built by `tests/fixtures/generate.py` identify the bytes on which each cited observation was made. The generator now links every Windows reference executable through a process entry that passes the program's result to `ExitProcess`, so the current bytes differ. The current digests are recorded by the reference baselines in `tests/differential/reference/`, and the Windows and Wine reference stages verify them. [Why the exit entry exists](../../../../docs/research/reference-process-reliability.md#findings) · [Exit-entry guard](../../../integration/test_reference_entry.py)

| Fixture | Pinned Wine 8 reference |
| --- | --- |
| `startup/return` | Normal return from `main` yields status 42. |
| `startup/argc`, `startup/argc_none` | The same C source returns 42 with two arguments and 1 with none beyond the executable name. |
| `startup/argv` | Status 42 requires both expected strings, the initialized global and the initial zero in writable storage. |
| `startup/argv_edges` | Status 42 checks the guest PE basename, a null pointer after the last element, empty strings, a tab, embedded quotes, runs of backslashes before a quote and trailing backslashes. |
| `startup/globals` | Status 42 requires the initial values in `.data` and `.bss`, followed by a write and readback. The globals are volatile to preserve these accesses in Release. |
| `startup/cleanup` | The C constructor writes `I`, `main` writes `M`, then the registered handlers write `BA`. The four stdout bytes and exit status 42 test normal CRT termination. The markers use Win32 output directly. |
| `startup/puts` | The application calls the imported `msvcrt.dll!puts` and returns 0. Default text mode emits exactly 15 stdout bytes, `Hello from C!\r\n`, including the carriage return. |

All cases produced empty stderr in both configurations. The fixtures with no output in the table produced empty stdout.

## Reproduce

Run from the repository root with the documented build dependencies. The Windows build and reference steps use the prepared Docker images. The native comparison runs directly on an ARM64 Mac.

```sh
make provision-fixtures
./tools/build-windows-fixtures.sh --all
for config in debug release; do
    for fixture in argc argc_none return argv argv_edges globals puts cleanup; do
        ./tools/run-windows-references.sh --config "$config" --fixture "startup/$fixture" || exit 1
    done
done
make
python3 -B tests/differential/startup.py
```

Select one comparison with `python3 -B tests/differential/startup.py --fixture startup/argv --config debug`. The runner verifies the exported binary and Wine publication, passes the PE to `forge lift --executable`, checks the output’s Mach-O architecture, file type and linked dependencies, and executes it with the manifest argument vector. The source PE snapshot expires before execution. Each run has its own directory under `build/differential/startup/`. Its per-case `result.json` records stage outcomes. A failed translation exits the comparison with status 1 and leaves native execution and byte comparison pending. Compiler output and available stream files sit next to the report. [Source files](.) · [Reference invocations](../../manifests/startup)

The report retains the compiler's structured diagnostic, including the original stage, code and readiness context. For a native link failure it records successful translation and a failed native build. A publication error can also come from the output-path preflight, so earlier stages show `unknown` when the diagnostic cannot establish their outcome. A missing or malformed diagnostic fails the compiler invocation.

## Startup inventory

The following RVAs describe the canonical Debug `crt_argc.exe` (SHA-256 `e2192c63caae30f8dfe5697c3bec3888abcb7831cd7fe33a0f07c09309b0bfb6`). They are inspection evidence for this build. Compiler recovery must derive targets from the input image.

- **Loading.** This AMD64 PE32+ console image has preferred base `0x140000000`, 45 DIR64 relocations and 45 unwind entries. `.text` is executable/readable. `.data`, `.bss`, `.idata`, `.CRT` and `.tls` are readable/writable. `.rdata`, `.pdata`, `.xdata` and `.reloc` are readable. The TLS directory at `0x4020` supplies eight template bytes, index RVA `0x708c`, and a null-terminated callback array at `0x9038`. The loader calls `0x1690` and `0x1660` in that order on process attach. The first initializes a critical section.
- **CRT initialization.** The PE entry `mainCRTStartup` at `0x14d0` calls `__tmainCRTStartup` at `0x1180`. Startup uses `rep stosq`, `gs:[0x30]` to read the NT_TIB and its stack base, and an interlocked startup lock. It invokes the C and C++-named initialization tables through MSVCRT `_initterm`. One guest initializer calls `__getmainargs`. The CRT then calls its own TLS initializer with `DLL_THREAD_ATTACH`, executes its runtime relocator, registers the guest top-level exception filter and initializes x87 state. A stack probe executes before the relocator tests the empty pseudo-relocation list. The linked executable’s ordinary base relocations are separate.
- **Application and termination.** Startup duplicates the argument strings through imported `malloc`, `strlen` and `memcpy`, calls `__main` to run the linked constructor machinery, writes the CRT environment pointer, calls the application at `0x1530` from `0x13a9`, then calls MSVCRT `exit` at `0x14a8`. The application itself checks the count. Two startup wrappers have C exception scopes. The console scope covers `[0x14d4, 0x14e7)` and uses `__C_specific_handler` at thunk `0x1560`, guest filter `0x1dd0`, and continuation `0x14e7`. Exception dispatch requires a separate test from a successfully observed normal return.

| Imported DLL | Required ordinary load-time symbols in the primary fixture |
| --- | --- |
| KERNEL32.dll | DeleteCriticalSection, EnterCriticalSection, GetLastError, GetStartupInfoA, InitializeCriticalSection, LeaveCriticalSection, SetUnhandledExceptionFilter, Sleep, TlsGetValue, VirtualProtect, VirtualQuery, __C_specific_handler |
| msvcrt.dll | __getmainargs, __initenv, __iob_func, __set_app_type, __setusermatherr, _acmdln, _amsg_exit, _cexit, _commode, _fmode, _initterm, _onexit, abort, calloc, exit, fprintf, free, fwrite, malloc, memcpy, signal, strlen, strncmp, vfprintf |

MSVCRT exports `__initenv`, `_acmdln`, `_commode` and `_fmode` as data. The argument comparison programs add `msvcrt.dll!strcmp`, the cleanup markers add KERNEL32 `GetStdHandle`, `WriteFile` and `ExitProcess`, and the text output program adds `msvcrt.dll!puts`. Load-time binding includes imports used only on exceptional or inactive paths. [MinGW-w64 startup source](https://github.com/mingw-w64/mingw-w64/blob/v10.0.0/mingw-w64-crt/crt/crtexe.c) · [PE TLS callback rules](https://learn.microsoft.com/en-us/windows/win32/debug/pe-format#tls-callback-functions)

## Native recovery boundary

Forge recovers the guest startup call at `0x124a` by validating both immutable, relocated pointer cells feeding RAX and the intervening null guard. The regression executable returns 42 through that call. Mutations exercise a branch back into the call, a clobbered target register, a reversed null guard, writable cells, an out-of-image target, and a missing relocation on either field. [Recovery tests](../../../integration/test_functions.py)

The Debug `startup/argc` PE loads `KERNEL32.dll!Sleep` into R12 at `0x11c8` from IAT slot `0x81a8`. The contention path passes 1000 milliseconds in ECX at the register call `0x11e6` and retries the startup lock. On the uncontended path, the runtime relocator still saves R12 on the guest stack. Forge now proves the binding across the loop. A separately linked PE exercises `Sleep(0)`, runs a register-held `SetLastError` call twice and zero times, and checks the imported address after a nested callee saves and restores R12. Its Windows PE under pinned Wine and its standalone ARM64 translation both returned 42 with empty streams. [Regression source](../../../fixtures/executable-import-register.s) · [Imported call recovery](../../../../docs/program-architecture.md#imported-call-recovery)

All 16 original inputs now resolve the registration call at `0x1258` to `KERNEL32.dll!SetUnhandledExceptionFilter`. In the primary PE, `0x1251` loads RCX from the DIR64 pointer cell at `0x44c0`. Its target is the guest filter at RVA `0x1dd0` in Debug and `0x1da0` in Release. The call uses IAT slot `0x81a0`, then `0x126c` stores RAX as the previous filter. The original diagnostic occurred during lifting, before guest execution. [Readiness regression](../../test_native_differential.py) · [Registration contract](../../../../docs/runtime-architecture.md#top-level-exception-filter-registration)

The focused PE installs two distinct filters, restores a previous filter from guest storage, clears it, and verifies each returned address. Its SHA-256 is `9919f98845de11676dc6767f39935ebf77b80dabb2f4deeb1ea4aefc2067235b`. Pinned Wine 8 and the standalone ARM64 executable returned 42 with empty stdout and stderr. The ARM64 result also matched at a guest base offset by `0x30000000`. A separate native test installs a filter and reads unmapped guest address 1. It exits 125 with the original memory fault. [Fixture source](../../../fixtures/executable-top-level-filter.s) · [ARM64 integration tests](../../../integration/test_executable.py)

The PE also uses this guest function for its entry's C-specific exception scope. The protected call at `0x14e1` enters the CRT and its callees. On exception delivery the Debug filter could read the guest exception record, call a signal handler at `0x1e5b`, request continued execution at `0x1e5d`, or chain to a previous handler at `0x1e83`. Forge supports registering the address. A subsequent guest fault still ends the invocation with its original result. [Process result ABI](../../../../runtime/include/forge/process.h) · [Windows filter contract](https://learn.microsoft.com/en-us/windows/win32/api/errhandlingapi/nf-errhandlingapi-setunhandledexceptionfilter)

The focused argv PE executes the original load chain through the writable `__getmainargs` output, the argv vector, and `strlen(argv[1])`. On ARM64 and pinned Wine, empty, one-byte, four-byte and space-containing arguments return 0, 1, 4 and 9 with empty output streams. The original PE passes a null fifth argument to `__getmainargs`, which produces `0xc0000005` on Windows Server 2022 for all four inputs. The cross-platform length variant supplies an initialized zero DWORD for this argument and uses the same argv loads and `strlen` call. The native tests repeat at guest base `0x180000000` and run the original artifact in two independently registered processes with different arguments. [Length fixture](../../../fixtures/crt-argv-strlen.s) · [Executable comparisons](../../../integration/test_executable.py)

The copy PE also passes a pointer to an initialized zero DWORD. It copies the runtime string and its NUL through `malloc` and `memcpy`, reloads the returned guest VA, checks every byte, and frees the allocation. It overwrites an argv element and checks the replacement through a scalar load, an ordinary `strlen` call and an imported tail. [Copy fixture](../../../fixtures/crt-argv-copy.s)

A third fixture loads a relocated pointer from writable PE storage. Only the service needs its target bytes. Both the dynamic and static entries return 11. On the local Debug ARM64 build the static entry retained 1,036 backing bytes and produced a 1,102,984-byte executable. The dynamic entry retained 38,592 backing bytes and produced a 1,136,008-byte executable. This fixture includes a separate 32 KiB initialized section to make conservative selection measurable. Dynamic output-only and zero-count controls still execute with an additional 32 MiB immutable section. The dynamic input reports an image-budget failure for that image. [Backing fixture](../../../fixtures/crt-service-buffers.s) · [Runtime contract](../../../../docs/runtime-architecture.md#managed-service-data-addresses)

### Legacy argv data probe

The [opt-in PE](../../../fixtures/crt-argv-data.s) has no linked CRT startup. The [driver](../../../integration/argv_fixture.py) builds it with LLVM 23.1.5, checks the ordinary `msvcrt.dll!__argv` slot and the entry and post-copy loads, and verifies both calls through `__getmainargs`. Each fifth argument points to an initialized zero DWORD. The [qrencode inventory](../../../../docs/research/application-workloads/a2-1/readiness.md) records demand at `0x29338` and `0x25338`. Those RVAs belong to the frozen images only.

Run the build from the repository root with `LLVM_CONFIG` selecting the pinned tools. This step only produces and inspects the PE.

```sh
python3 -B tests/integration/argv_fixture.py build "$("$LLVM_CONFIG" --bindir)" build/tmp/argv-data.exe
```

**Deferred comparison.** Use the same PE on Windows x64 and with a separately built Forge on macOS ARM64. Each command needs a fresh output directory. Compare only records with matching PE SHA-256 and arguments. The Windows run uses the system DLL. The Forge run checks the data binding in the lift diagnostic before running the managed executable.

```sh
# Windows x64
python -B tests/integration/argv_fixture.py capture build/tmp/argv-data.exe build/tmp/argv-windows
# macOS ARM64
python3 -B tests/integration/argv_fixture.py capture build/tmp/argv-data.exe build/tmp/argv-forge --forge "$FORGE"
```

The input arguments are `"a b"` and `""`. Both observed children receive only `FORGE=a b` in the supplied environment. Host tools retain their normal environment. Check the recorded environment in `raw.json` along with the arguments and PE digest. The provisional Forge expectation is exit 42, empty stderr and the following 52 bytes on stdout. The driver writes `raw.json` with full status and both streams in hex before checking literals. A mismatch preserves the observation for review. No pointer value crosses processes.

| Offset | Observation | Forge development expectation |
| --- | --- | --- |
| 0 and 16 | One 16-byte row per call. Little-endian argc, four byte flags, then four bytes each from returned and global argv[1] | argc 3. Stable cell, equal vectors, equal string pointers and null global argv[3] all true. Both strings are `61 20 62 00`. |
| 32–35 | Initial cell null, first byte of global argv[2], second returned vector distinct, second returned argv[1] distinct | `01 00 01 01` |
| 36–43 | Application copy after mutation, then argv[1] reloaded through the slot | `21 20 62 00 61 20 62 00` |
| 44–51 | Two little-endian return DWORDs | Both zero |

This probe has no legacy Windows result yet. [Development policy and remaining questions](../../../../docs/runtime-architecture.md#process-parameters-and-legacy-msvcrt-storage)

## Compatibility boundary

For the primary PE, Forge recognizes 33 of 36 load-time symbols. These include the four KERNEL32 critical-section services, KERNEL32 `GetLastError`, `GetStartupInfoA`, `SetUnhandledExceptionFilter`, `Sleep`, `TlsGetValue`, `VirtualProtect` and `VirtualQuery`, the eighteen MSVCRT functions `__getmainargs`, `__iob_func`, `__set_app_type`, `__setusermatherr`, `_amsg_exit`, `_cexit`, `_initterm`, `_onexit`, `abort`, `calloc`, `exit`, `free`, `fwrite`, `malloc`, `memcpy`, `strlen`, `strncmp` and `vfprintf`, and the four MSVCRT data exports. KERNEL32 `__C_specific_handler` and MSVCRT `fprintf` and `signal` still lack service bindings. The argument fixture’s additional `strcmp` import has a binding.

In `__tmainCRTStartup`, the startup conflict branch loads error 31 at `0x1407`. Forge recovers the terminating call at `0x140c` to **`msvcrt.dll!_amsg_exit`**. In the primary PE the thunk is at `0x26b0` in Debug and `0x2680` in Release, both jumping through IAT slot `0x8208`. Separate focused PEs execute `_amsg_exit(31)` through the same import-thunk shape and exercise an unused import. [Original Windows, Wine and ARM64 observations](amsg-exit/) · [Lifted tests](../../../integration/test_executable.py)

Forge now resolves the direct call to **`msvcrt.dll!_initterm` at `0x142a`**. In the primary PE the Debug thunk at `0x26c0` and Release thunk at `0x2690` both jump through IAT slot `0x8228`. RCX and RDX obtain relocated `__xc_a` and `__xc_z`. The initializer evidence records the range `[0x9000, 0x9010)` and guest target `pre_cpp_init` at `0x1130`. The first qword is null. An isolated copy of the Debug PE follows this initializer to `__getmainargs`. A second isolated copy follows the original call at `0x1494` through the range `[0x9018, 0x9028)` to `pre_c_init` at `0x1010`, where recovery passes the DOS signature comparison at `0x1044` and resolves the application-type call at `0x1072`. The cross-function jump from `__mingw_setusermatherr` at `0x1dc7` now binds through the `__setusermatherr` thunk at `0x26a8` and IAT slot `0x81f8`, so this nested path (`_initterm` → `pre_c_init` → wrapper → imported tail) completes recovery. Executable admission then reports `EXECUTABLE_UNSUPPORTED_STARTUP` because the PE requires TLS initialization. Both probes validate the original argument setup, import and table. [Conventional PE regressions](../../test_native_differential.py)

The focused executable imports the real legacy MSVCRT function. One initializer replaces a later slot in writable `.CRT`, and the caller checks the resulting order (21222), heap value (42), guest stack state and last error (73). Its SHA-256 is `fad082d17485aff8adf965d5168c85c92f748cbe6b0141f3ed5f1da82bd0ba58`. Pinned Wine 8 and standalone ARM64 both return 42 with empty streams. ARM64 also returns 42 at a guest base offset by `0x30000000` and in each of two independent processes registered from one artifact. The nested-table executable returns 42 with stdout `MMM`. The terminal variant exits 57 with empty streams before the next initializer or the caller can write a marker. [Fixture source](../../../fixtures/crt-initterm.s) · [Failure and isolation tests](../../../integration/test_executable.py) · [Initializer calling contract](../../../../docs/runtime-architecture.md#crt-initializer-callback-design)

Four focused PEs reproduce the original math-error wrapper inside an `_initterm` initializer: install, replace, clear and a direct IAT control. Their SHA-256 values are `4b52d7f03f60873c33a21a8a5f147813fc6b0f269595dad46e62fe6315a49f55` (install), `b119ce4560caa2a351503d1c43beea1dfa3e673514d6075ff1773d51dbe720a7` (replace), `a3860f5bd927fb2db61abb2e5d0a80d2a3803af764c32ca38902f16244d3bcb1` (clear) and `8698247db2dfe1e54130a977aa6ec402910ee5847a82814899890a0c878a050a` (direct). Standalone ARM64 returns 42 with empty streams at both tested guest bases, and the managed harness observes the retained handler after each run. The Windows Server 2022 and pinned Wine reference stages require the same result. The registration contract, reference oracle and admission boundary are described in the runtime architecture. [Fixture source](../../../fixtures/crt-matherr.s) · [Math-error registration](../../../../docs/runtime-architecture.md#legacy-msvcrt-math-error-handler-registration)

The spill regression reloads a caller-local string pointer after an empty table and again after an all-NULL table. The test shortens the raw extent of a read-only section so four bytes of its eight-byte endpoint pointer come from the PE loader’s zero fill. That PE returned 2 with empty streams under pinned Wine and on ARM64 at guest bases `0x400000` and `0x180000000`. [Fixture source](../../../fixtures/crt-initterm-spill.s) · [PE layout and execution tests](../../../integration/test_executable.py)

Forge resolves the `GetStartupInfoA` IAT call at RVA `0x1453` and both termination thunks in `__tmainCRTStartup`. The managed path calls `_cexit` at `0x1460`, while the ordinary path calls `exit(mainret)` at `0x14a8`. Recovery reaches the C initializer `pre_c_init`. Its operand-size-prefixed comparison checks the PE’s DOS signature at RVA `0x1044`. [MinGW startup](https://github.com/mingw-w64/mingw-w64/blob/v10.0.0/mingw-w64-crt/crt/crtexe.c) · [Runtime termination contract](../../../../docs/runtime-architecture.md#legacy-msvcrt-termination-handlers)

The original A-only, W-only and combined probes returned 1 on Windows Server 2022 because they assumed a null reserved pointer. Forge now matches that outcome. The field probe checks the observed padding and all three handle slots. With startup flags clear it returns 42 on Windows and Forge, and 44 on pinned Wine 8. With the captured standard handles it returns 43 on Windows and Wine. The ARM64 fault variant places the last byte on the protected outer return address and reports a write fault at `0x70000fd8`. The companion raw records cover both A/W views before and after replacing stdout with stderr. [Compared fields and original bytes](termination/) · [Executable tests](../../../integration/test_executable.py)

Run `./tools/test-forge.sh --executable-reference` for the captured case. To reproduce the direct Wine 8 observation after `make fixtures`, run from the repository root:

```sh
reference=$(python3 -B tests/differential/fixture_images.py --id reference)
docker run --rm --platform linux/amd64 --network none --cap-drop ALL \
    --security-opt no-new-privileges -v "$PWD/build/dev/fixtures/Debug:/input:ro" \
    --entrypoint /bin/sh "$reference" -c '
        for variant in a w aw; do
            /usr/lib/wine/wine64 "/input/executable-startup-info-$variant.exe"
            test "$?" -eq 44 || exit 1
        done'
```

### Legacy CRT application type observations

The SDK-free fixture calls the system DLL through a linker thunk and directly through its IAT inside an `_initterm` initializer. In order, the six low DWORDs are 1, 2, 0, −7, −2147483648 and 1. Each call receives nonzero high RCX bits. The probe obtains the errno address once, seeds both error cells, then records their values immediately after each call. Status 42 also checks continuation, saved RBX, a stack sentinel and the guest `__mingw_app_type` canary. Both console and GUI PE variants write six little-endian DWORD pairs to stdout. The expected (last error, errno) pairs are (700,100), (708,108), (716,116), (724,124), (732,132) and (740,140). [Probe source](../../../fixtures/crt-app-type.s)

**Observed on Windows Server 2022.** The console and GUI PEs both returned 42 with the six expected pairs and empty stderr. A console PE that selected type 2 immediately before `_amsg_exit(8)` returned 255 and wrote the same 57 stderr bytes as the explicit-console and no-setter controls. All three had empty stdout. A call with a GUI argument therefore preserves the console program’s observed fatal route on this DLL. The Windows test omits GUI-subsystem R6008, which can display a modal dialog. [Windows observations and PE hashes](https://github.com/RecastIR/forge/actions/runs/45532412809/job/138935486883)

**Static evidence from the same Windows DLL.** The runner’s `System32/msvcrt.dll` and the Microsoft symbol image have SHA-256 `dde047f12a6b954773284e058631d9939ed1ef1d0f853d4343c320774129ab6e`. The DWORD at RVA `0x99424` starts at zero in the file. Initialization at `0x7dcc` and the exported setter at `0x2df30` call the same selector at `0x335b8`. It saves ECX, reads the main module’s PE subsystem and returns 2 for Windows GUI or 1 for Windows CUI. It returns the original 32-bit argument when it cannot select either subsystem. The setter stores the selected DWORD. Under default error mode the fatal path tests that cell for console type at `0x3f369` and `0x3f3ef`. Its message lookup at `0x3f394` returns early for unknown identifiers. The GUI path also skips the newline fragment (252). The bounded Windows test exercises both silent paths with GUI-subsystem PEs. The caller-value fallback is a disassembly finding. No private storage was queried by the probe. Interactive dialog contents and responses remain unmeasured. [Microsoft symbol image](https://msdl.microsoft.com/download/symbols/msvcrt.dll/EE390ECBa3000/msvcrt.dll)

Pinned Wine 8 and Forge ARM64 returned 42 with these 48 stdout bytes and empty stderr for both variants. Wine source initializes the state to 0 and assigns the supplied integer. Its default-mode fatal diagnostic chooses a message box for type 2. The pinned, headless Wine observer returned 255 with empty redirected streams for the fatal probes. A silent headless run does not establish what appeared on a desktop. MinGW-w64 uses the setter in startup and separately supplies a local stub. The fixture’s import table names the legacy DLL export. [Wine state](https://github.com/wine-mirror/wine/blob/wine-8.0/dlls/msvcrt/data.c) · [Wine fatal routing](https://github.com/wine-mirror/wine/blob/wine-8.0/dlls/msvcrt/exit.c) · [MinGW startup](https://github.com/mingw-w64/mingw-w64/blob/v10.0.0/mingw-w64-crt/crt/crtexe.c) · [MinGW local setter](https://github.com/mingw-w64/mingw-w64/blob/v10.0.0/mingw-w64-crt/misc/__set_app_type.c)

The hosted Windows test verifies the producer manifest and prints each PE hash, full exit status and stream fingerprints. The Wine consumer verifies the same manifest before execution. The macOS producer runs the standalone translation of each supported case and checks Forge’s unsupported result for the GUI fatal route. [Reference inputs](../../reference/executable-inputs.txt) · [Executable tests](../../../integration/test_executable.py)

### Legacy standard-stream observations

The SDK-free observer snapshots all three x64 FILE records, calls `fwrite` and records its complete-element result, errno, last error and stream fields. A direct Win32 marker before and after returning `_cexit` distinguishes pending bytes from bytes already written. Each case starts in a fresh process and redirects each output independently to a pipe or a regular file. Focused assembly inputs exercise the same DLL calls through import thunks and IAT slots on Windows, pinned Wine and translated ARM64, including callback output, independent stdout/stderr, alternate guest bases, and a dynamic source crossing two read-only sections. [C observer](../../../fixtures/crt-stream-reference.c) · [Guest calls and callback](../../../fixtures/crt-streams.s) · [FILE snapshots](../../../fixtures/crt-stream-state.s)

Both Windows Server 2022 and pinned Wine keep a six-byte write pending on either output with cursor displacement 6, count 4090, flags 10 and capacity 4096. Direct markers precede that data. A 4096-byte first write bypasses the buffer. A 4097-byte write leaves one byte pending. Both translate LF, including in existing CRLF, and preserve embedded NUL. With separate stdout and stderr, the callback fixture exits 42 with stdout hex `2341000d0a420d0d0a5a` and stderr hex `0d0d0a5a23`. A shared descriptor receives the concatenation in stdout-then-stderr cleanup order.

Windows preallocates stdin's buffer and sets flags 257. Wine starts with flags 1 and no buffer. Windows reports errno 22 with unchanged last error for both overflowing products. Wine wraps the size product. Windows allows empty transfers with invalid stream pointers. Wine can fault in those cases. The native runtime follows Windows for these differences. Both references distinguish a buffered write after closing an output handle from an immediate failed full-block write. The latter returns zero and sets the stream-error flag, errno 9 and last error 6. [Windows Server 2022 measurement](https://github.com/RecastIR/forge/actions/runs/45918949331/job/140248746507) · [Reference driver](../../reference/crt_streams.py)

Windows Server 2022 used MSVCRT 7.0.20348.5756 (SHA-256 `dde047f12a6b954773284e058631d9939ed1ef1d0f853d4343c320774129ab6e`). The extended cases preserve seeded last error 91 for null parameters and overflow. A small stdin write sets errno 9 and its error flag. An invalid non-null source on this path faults when the CRT fetches the first byte. A full-block write to read-only stdin also sets last error 5. A buffered write to missing stdout returns three elements with errno 9, while a full-block write returns zero. A disconnected pipe reports errno 22 and last error 232 on a direct write. After `_amsg_exit(8)` the pending stderr bytes follow the R6008 diagnostic. The Windows fixture records diagnostic-bearing streams by byte count and SHA-256. The separate regular-file and pipe records include the full process status and all observed legacy scalar fields. The Wine capture parent waits for loader readiness and collects the full DWORD status directly from the child, including access violations on invalid streams and sources. Both launchers give ordinary probes a read-only `NUL` stdin, including when the parent has writable stdin. The missing-handle case explicitly clears stdin and stdout. Windows crash comparisons check both complete byte streams. For a Wine access violation the comparator checks the exact guest records and the start of each channel’s debugger message before ignoring its volatile dump. [Windows failure measurements](https://github.com/RecastIR/forge/actions/runs/45920431752/job/140252513978) · [Windows reference rows](../../reference/crt-stream-windows.json) · [Wine reference rows](../../reference/crt-stream-wine.json)

With seven physical bytes available, the Windows nonblocking pipe accepted none of the direct CRT request. The call returned zero, set errno 28, preserved last error 91 and set the stream-error bit. With 5119 bytes available, the same 8192-byte input committed 5119 physical bytes, including two inserted CRs. The returned 2558 complete two-byte elements exclude the final odd source byte. Errno 37 and last error 91 survived. Native ARM64 reproduces both the file state and the committed bytes. [Windows positive-prefix run](https://github.com/RecastIR/forge/actions/runs/45921724760) · [Direct-transfer fixture](../../../fixtures/crt-stream-block.s)

### Legacy puts

The SDK-free `crt-puts-hello.exe` imports only `msvcrt.dll!puts`. Windows Server 2022, pinned Wine 8 and translated ARM64 return zero with stdout `Hello from C!\r\n` and empty stderr. The mixed probes alternate `puts` and `fwrite`, change a guest string before reading it, and read another string across two adjacent sections. The raw Win32 marker follows returning `_cexit` and appears first on stdout. Normal return, `exit` and `ExitProcess` each drain the pending data once. The record on stderr contains signed EAX, errno, last error, FILE flags, 64-bit cursor displacement, remaining capacity and descriptor number. The separately buffered stderr marker follows the record. [SDK-free probes](../../../fixtures/crt-puts.s) · [PE hashes and reference expectations](../../reference/crt-puts.json)

The heap probe prints `BC` from interior pointers into eight-byte `malloc` and `calloc` blocks. The immutable probe prints `OK` from a read-only section immediately before a writable section larger than Forge’s mapping budget. Each reference backend runs every ordinary probe through both a pipe and a regular file and checks the complete set of runs against its reviewed baseline.

For the two Wine access violations, the comparator checks the `strlen` and `puts` frames, the fixture’s return RVA and the saved return PC on the guest stack. The non-null probe computes its argument from the pre-call RSP plus `0x40000000`. Both debugger reports and RCX must identify that address. The null probe requires zero. Only then does the comparator discard the volatile debugger dump. [Reference runner](../../reference/crt_puts.py)

Windows Server 2022 returned −1 for null input with errno 22, preserved last error 91 and an untouched stdout record. Wine faulted on null input. Both systems terminated with an access violation on an inaccessible non-null string. Forge reports its checked read fault and skips terminal flushing. An 8,192-byte payload with two LF characters committed exactly 5,119 physical bytes to a partly full Windows pipe, returned −1, preserved errno 37 and last error 91, and set the stream-error bit.

The newline probe first buffers one byte and then supplies 4,095 payload bytes. When flushing for the LF fails on a broken pipe, Windows returns zero, sets errno 22 and last error 232, and retains one pending LF. Wine returns −1, records last error 233 and has zero pending bytes. With seven bytes free, Windows returns zero with errno 28 and unchanged last error, and emits exactly CR LF at termination. A read-only Windows handle sets errno 9 and last error 5 on a failed OS write. The direct payload and LF-only failures have distinct return values on the same handle. [Windows Server 2022 measurements](https://github.com/RecastIR/forge/actions/runs/45994424624/job/140496000595) · [Wine 8 stream implementation](https://github.com/wine-mirror/wine/blob/wine-8.0/dlls/msvcrt/file.c#L4639-L4656)

### Legacy vfprintf

Twenty-three producer-hashed x64 PEs call the legacy DLL through a C variadic wrapper or a direct import. The direct cases exercise mapped argument slots and an unused argument pointer. The wrapper uses `va_start` and `va_end`. The mixed call crosses the register-to-stack boundary and writes only the low four bytes of its stack-passed 32-bit integers. The stream observer records signed EAX, errno, last error, FILE flags, cursor displacement and remaining capacity. Two small literal-only fixtures return EAX directly so the observer’s own memory reads do not affect their image selection. Both Windows Server 2022 (MSVCRT 7.0.20348.5756) and pinned Wine 8 ran each PE through a pipe and a regular file. ARM64 runs the same inputs at guest bases `0x140000000` and `0x180000000`. The pointer test checks the relocated address itself before comparing the rest of the Windows observation. [Compiled wrapper](../../../fixtures/crt-vfprintf.c) · [Recorded PE hashes and observations](../../reference/crt-vfprintf.json) · [Windows Server 2022 capture](https://github.com/RecastIR/forge/actions/runs/46026939471/job/140609630707)

Both references print sixteen uppercase hexadecimal digits for a pointer, including sixteen zeroes for null, and print `(null)` for a null narrow string. The mixed write returns 76 logical characters, including one LF. The preceding one-byte `fwrite` leaves the stdout cursor at 77 after formatting. The direct marker still precedes the pending stdout after `_cexit`, and the final stderr drain appends the independent literal `stderr` to the binary report. For −42 with `%+08.5i`, Windows emits two spaces followed by `-00042`. Wine emits `-0000042`. Forge follows Windows. Both references print `beforeqafter` for `before%qafter`. Forge reports unsupported before writing a prefix. [Fixture and format strings](../../../fixtures/crt-vfprintf.s) · [Supported grammar and limits](../../../../docs/runtime-architecture.md#legacy-msvcrt-standard-streams)

On Windows, a null format or null FILE returns −1, sets errno 22, and preserves last error 91 and the initial stdout fields. Empty output returns zero without allocating a buffer, even with a missing handle, where errno becomes 9. An ordinary 4,097-character call returns 4,097 and leaves its final character pending. If the 4,096-byte flush fails, the call returns −1, sets the stream-error bit and leaves that character pending for termination. A disconnected pipe produces errno 22 and last error 232. A full pipe or one with seven available bytes produces errno 28 and preserves last error. Missing stdout gives errno 9 with unchanged last error. ARM64 checks both the committed bytes and the pending FILE state against each Windows observation. [Reference runner](../../reference/crt_vfprintf.py) · [ARM64 comparison](../../../integration/test_executable.py)

With missing stdout, a 4,096-character field followed by `%4d` or `%+d` with value 23 returns 1. The failed flush retains the triggering space or sign, then the two digits advance the count from −1 to 1. The FILE error bit stays set, three characters remain pending and the buffer has room for 4,093 more. A failure inside the digit string or trailing padding instead returns −1. The missing-descriptor check also precedes argument reads. Both a narrow string pointing into errno initialized to 0x4141 and a mapped decimal slot backed by errno initialized to 37 observe the new value 9. Each returns 1 and leaves one byte pending. [Field and errno probes](../../../fixtures/crt-vfprintf.s) · [Windows Server 2022 capture](https://github.com/RecastIR/forge/actions/runs/46045152729/job/140671068204)

The precision probe prints 42 with precisions 512, 513 and 4,096, then with width 4,096 and precision 513. Including three separators, Windows writes 5,635 characters and Wine writes 9,220. On a nearly full pipe, the narrow-string probe with incoming errno 42 commits exactly 5,119 physical bytes. After the failed flush it retains the triggering byte, inserts the legacy replacement character and continues the string. The call returns 1 with three bytes pending. [Independent reference observations](../../reference/crt-vfprintf.json)

The two literal-only inputs use an invalid argument-list pointer. With an unused 32 MiB read-only section added, the empty format exits 0 and the nonempty format prints `plain text` and exits 10 at both guest bases. A mutable format or a percent directive at the same call site still triggers the image budget diagnostic. [ARM64 image-selection tests](../../../integration/test_executable.py)

### Legacy abort reference probes

Five SDK-free console PEs use the fixture producer's existing x64 assembler and linker. Four contain a relative call to an import thunk for `msvcrt.dll!abort`. The control retains the load-time import and calls `exit(3)`. The following RVAs come from the producer PEs' disassembly and import tables.

| Probe | Abort call RVA | Thunk RVA | IAT slot RVA |
| --- | --- | --- | --- |
| Direct | 0x1037 | 0x10a0 | 0x2068 |
| Buffered | 0x108b | 0x1130 | 0x20a0 |
| Initializer | 0x1045 | 0x10c0 | 0x2078 |
| Cleanup | 0x105e | 0x10e0 | 0x2080 |
| Control | unused | unused | 0x20b0 |

`WriteFile` commits `R` on entry and `B` immediately before the terminal call. The buffered probe stages `o\n` via `fwrite(stdout)` and `e\n` via `vfprintf(stderr)` before `B`. Windows and Wine both produce `RBo\r\ne\r\n` when the two handles share one file. The normal control produces `RBHo\r\ne\r\n`, where `H` comes from its registered handler. Neither callback abort reaches a later callback or its `X` continuation. A detached child with null stderr and a child with a disconnected stderr pipe both commit `RB` on stdout. Giving the buffered probe a pipe writer whose reader has already closed leaves stdout `RBo\r\n` and exit status 3. A null stderr field in the observations denotes an unavailable or merged stream. Empty hex denotes a captured stream with zero bytes. The parent reads the child's full DWORD and treats a failed launch, missing marker, timeout, forced kill or failed capture as an error. [Probe](../../../fixtures/crt-abort.s) · [Windows data](../../reference/crt-abort-windows.json) · [Wine data](../../reference/crt-abort-wine.json) · [Runtime contract](../../../../docs/runtime-architecture.md#legacy-msvcrt-abort)

### Startup comparison results

The [persistent destructor cursor matrix](#persistent-destructor-cursor) records the current stage results for all 16 original inputs.

All 16 original PEs have a writable `.CRT` section with `__xd_a` at RVA `0x9050` and `__xd_z` at `0x9058`. Both RIP-relative LEAs resolve to `0x9058`. The half-open initializer range contains zero slots. In primary Debug, the empty branch at `0x16d1` skips the loop. The qword load at `0x16d8` feeds the NULL guard and the call at `0x16e0`. The NULL path and a successful return rejoin at `0x16e2`, where RBX advances by eight. The backedge at `0x16e9` returns to the load. The older outer function sets `_CRT_MT` to 2 and calls `__mingw_TLScallback` for process attach. Thread attach traverses the range of no-argument functions. The newer MinGW implementation has a different outer function. [Linked CRT source](https://github.com/mingw-w64/mingw-w64/blob/v10.0.0/mingw-w64-crt/crt/tlssup.c) · [Later implementation](https://github.com/mingw-w64/mingw-w64/blob/9c44fc5d65f515470dbb6febac91c33c2b58edbc/mingw-w64-crt/crt/tlsdyn.c)

All 16 producer PEs take the signed empty-range branch in the linked relocator. The proof is present in each full executable diagnostic before recovery reaches its first missing binding. Compared with `fb46c1a`, each partial report has 11 fewer resolved guest call sites, four fewer unresolved sites and six fewer execution-required services. Every original import descriptor, symbol, IAT slot and catalogue classification matched its baseline. All 16 reference checks passed. Recovery and translation failed, and native build, publication, verification, execution and comparison remain unrun.

In primary Debug the unwind extent is `[0x1a20, 0x1d7b)`. The writable initialization check and update precede the section-count call at `0x1a62` and stack probe at `0x1a79`. The instructions at `0x1a7e` and `0x1a85` load R13 and RBX from separate DIR64 cells. Between these loads and the guard the guest clears the section count, allocates the probed stack space, computes its address and stores that pointer. The bytes at `0x1aa5` are `4c 89 e8 48 29 d8 48 83 f8 07 7e 90` (MOV RAX,R13, SUB RAX,RBX, CMP RAX,7, JLE). The two fields contain the same relocated guest address, so the 64-bit difference is zero. Signed JLE takes the existing epilogue at `0x1a41`. Primary Release has extent `[0x19f0, 0x1d4b)` and the same instruction sequence 0x30 bytes earlier. The linked sequence has no intervening call or alternate entry after the first bound definition. [Pinned source](https://github.com/mingw-w64/mingw-w64/blob/v10.0.0/mingw-w64-crt/crt/pseudo-reloc.c) · [Proof contract](../../../../docs/program-architecture.md#conditional-branch-evaluation-during-recovery)

| Fixture | PE | Relocator RVA | End / start cell RVAs | Common target RVA | JLE / taken / omitted RVAs | Resolved calls before → after | Unresolved before → after | Load-time symbols |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| argc | Debug | 0x1a20 | 0x4360 / 0x4370 | 0x48b0 | 0x1aaf / 0x1a41 / 0x1ab1 | 20 → 9 | 12 → 8 | 36 |
| argc_none | Debug | 0x1a20 | 0x4360 / 0x4370 | 0x48b0 | 0x1aaf / 0x1a41 / 0x1ab1 | 20 → 9 | 12 → 8 | 36 |
| argv | Debug | 0x1a90 | 0x4380 / 0x4390 | 0x48d0 | 0x1b1f / 0x1ab1 / 0x1b21 | 20 → 9 | 12 → 8 | 37 |
| argv_edges | Debug | 0x1b40 | 0x43c0 / 0x43d0 | 0x4910 | 0x1bcf / 0x1b61 / 0x1bd1 | 20 → 9 | 12 → 8 | 37 |
| cleanup | Debug | 0x1b10 | 0x4360 / 0x4370 | 0x48b0 | 0x1b9f / 0x1b31 / 0x1ba1 | 25 → 14 | 12 → 8 | 39 |
| globals | Debug | 0x1a40 | 0x4360 / 0x4370 | 0x48b0 | 0x1acf / 0x1a61 / 0x1ad1 | 20 → 9 | 12 → 8 | 36 |
| puts | Debug | 0x1a20 | 0x4380 / 0x4390 | 0x48d0 | 0x1aaf / 0x1a41 / 0x1ab1 | 20 → 9 | 12 → 8 | 37 |
| return | Debug | 0x1a10 | 0x4360 / 0x4370 | 0x48b0 | 0x1a9f / 0x1a31 / 0x1aa1 | 20 → 9 | 12 → 8 | 36 |
| argc | Release | 0x19f0 | 0x4360 / 0x4370 | 0x48b0 | 0x1a7f / 0x1a11 / 0x1a81 | 18 → 7 | 13 → 9 | 36 |
| argc_none | Release | 0x19f0 | 0x4360 / 0x4370 | 0x48b0 | 0x1a7f / 0x1a11 / 0x1a81 | 18 → 7 | 13 → 9 | 36 |
| argv | Release | 0x19f0 | 0x4380 / 0x4390 | 0x48d0 | 0x1a7f / 0x1a11 / 0x1a81 | 18 → 7 | 13 → 9 | 37 |
| argv_edges | Release | 0x19f0 | 0x43c0 / 0x43d0 | 0x4910 | 0x1a7f / 0x1a11 / 0x1a81 | 18 → 7 | 13 → 9 | 37 |
| cleanup | Release | 0x1a90 | 0x4360 / 0x4370 | 0x48b0 | 0x1b1f / 0x1ab1 / 0x1b21 | 18 → 7 | 14 → 10 | 39 |
| globals | Release | 0x19f0 | 0x4360 / 0x4370 | 0x48b0 | 0x1a7f / 0x1a11 / 0x1a81 | 18 → 7 | 13 → 9 | 36 |
| puts | Release | 0x19f0 | 0x4380 / 0x4390 | 0x48d0 | 0x1a7f / 0x1a11 / 0x1a81 | 18 → 7 | 13 → 9 | 37 |
| return | Release | 0x19f0 | 0x4360 / 0x4370 | 0x48b0 | 0x1a7f / 0x1a11 / 0x1a81 | 18 → 7 | 13 → 9 | 36 |

Each row has the same call-site layout relative to the relocator entry. Offsets `+0x11d`, `+0x1a7`, `+0x2ad`, `+0x2c3` and `+0x331` called the section-writing helper. Offsets `+0x26e`, `+0x349` and `+0x355` called the error reporter. Three additional resolved calls led from the helper to that reporter. The four omitted unresolved records were its two CRT stream lookups and the helper’s two PE-section lookup calls. The eliminated execution imports are KERNEL32 `GetLastError`, `VirtualProtect`, `VirtualQuery` and MSVCRT `abort`, `fwrite`, `vfprintf`. The protection-restoration loop was reachable only through the omitted fallthrough. No proof reads its mutable counter as constant. The normal initialization guard, section-count and stack-probe calls, shared epilogue, TLS callback and constructor tables retain their existing admission. Debug `startup/puts` still independently requires `puts`.

The SDK-free `executable-branch-proof` writes 12 before its guard, stores 30 between the pointer loads and comparison, and returns their sum from the selected continuation. The unreachable arm calls both an independently reached helper and an unsupported guest dependency. It also references `GetLastError`, whose original import binding survives pruning. The boundary executable exercises differences of 7 and 8, 32-bit wraparound, zero extension and signed comparison overflow. The Windows and pinned Wine reference checks use the macOS producer’s PEs and require 42 with empty streams. The ARM64 suite also checks a second guest base and a preceding fault at address 1. [Fixture](../../../fixtures/executable-branch-proof.s) · [Executable tests](../../../integration/test_executable.py)

The following RVAs identify the original error-reporting instructions and load-time bindings. Their bytes and IAT identities remain observable in the PE. The final stage table gives the bound math-error tail and the next failing call for each input.

| Fixture | PE | Error reporter RVA | Abort call RVA | File offset | Abort thunk RVA | Abort IAT RVA | VirtualQuery call / IAT RVAs | Reference exit, stdout |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| argc | Debug | 0x1840 | 0x18a3 | 0xea3 | 0x26d0 | 0x8238 | 0x195b / 0x81c0 | 42, empty |
| argc_none | Debug | 0x1840 | 0x18a3 | 0xea3 | 0x26d0 | 0x8238 | 0x195b / 0x81c0 | 1, empty |
| argv | Debug | 0x18b0 | 0x1913 | 0xf13 | 0x2740 | 0x8240 | 0x19cb / 0x81c8 | 42, empty |
| argv_edges | Debug | 0x1960 | 0x19c3 | 0xfc3 | 0x27f0 | 0x8240 | 0x1a7b / 0x81c8 | 42, empty |
| cleanup | Debug | 0x1930 | 0x1993 | 0xf93 | 0x27c0 | 0x8268 | 0x1a4b / 0x81e8 | 42, `IMBA` |
| globals | Debug | 0x1860 | 0x18c3 | 0xec3 | 0x26f0 | 0x8238 | 0x197b / 0x81c0 | 42, empty |
| puts | Debug | 0x1840 | 0x18a3 | 0xea3 | 0x26d0 | 0x8240 | 0x195b / 0x81c8 | 0, `Hello from C!\r\n` |
| return | Debug | 0x1830 | 0x1893 | 0xe93 | 0x26c0 | 0x8238 | 0x194b / 0x81c0 | 42, empty |
| argc | Release | 0x1810 | 0x1873 | 0xe73 | 0x26a0 | 0x8238 | 0x192b / 0x81c0 | 42, empty |
| argc_none | Release | 0x1810 | 0x1873 | 0xe73 | 0x26a0 | 0x8238 | 0x192b / 0x81c0 | 1, empty |
| argv | Release | 0x1810 | 0x1873 | 0xe73 | 0x26a0 | 0x8240 | 0x192b / 0x81c8 | 42, empty |
| argv_edges | Release | 0x1810 | 0x1873 | 0xe73 | 0x26a0 | 0x8240 | 0x192b / 0x81c8 | 42, empty |
| cleanup | Release | 0x18b0 | 0x1913 | 0xf13 | 0x2740 | 0x8268 | 0x19cb / 0x81e8 | 42, `IMBA` |
| globals | Release | 0x1810 | 0x1873 | 0xe73 | 0x26a0 | 0x8238 | 0x192b / 0x81c0 | 42, empty |
| puts | Release | 0x1810 | 0x1873 | 0xe73 | 0x26a0 | 0x8240 | 0x192b / 0x81c8 | 0, `Hello from C!\r\n` |
| return | Release | 0x1810 | 0x1873 | 0xe73 | 0x26a0 | 0x8238 | 0x192b / 0x81c0 | 42, empty |

The math-error registration rerun used the same sixteen producer PEs. Each matched its `SHA256SUMS` line, and the primary Debug and Release `crt_argc.exe` match the hashes above. All sixteen preserved Wine references passed. Every input now binds the original wrapper tail to `msvcrt.dll!__setusermatherr`, and recovery continues past it. Compared with the previous run:

- Every import descriptor, symbol name and IAT slot is unchanged.
- The only classification change is the catalogued-service flag of `__setusermatherr`.
- Branch proofs, initializer tables, bounded calls, TLS evidence and the entry exception scope are identical.
- The one new resolved edge is `__dyn_tls_init` → `__mingw_TLScallback`. `__tmainCRTStartup` reaches `__dyn_tls_init` through its existing guarded call at `0x124a`.

At the math-error registration revision, the next diagnostic in every input was `LIFT_UNSUPPORTED_CONTROL_FLOW` at the `CALL64m` to `KERNEL32.dll!DeleteCriticalSection` in `__mingw_TLScallback`. Recovery and translation fail. Native build, publication, artifact verification, execution and comparison remain unrun. Native startup comparisons completed: **0/16**.

Binding the tail shows that this path can be translated. It does not show that the original binaries execute it. `_MINGW_INSTALL_DEBUG_MATHERR` guards the wrapper call and starts at `0xffffffff`, and the Wine relay recorded no setter call. Task 13.3 remains open and Task 13.4 remains gated. [Regression assertions](../../test_native_differential.py)

| Fixture | PE | Bound tail / thunk / IAT RVA | `__dyn_tls_init` → `__mingw_TLScallback` | `DeleteCriticalSection` call / IAT RVA | Reference | Recovery | Translation | Native build | Publication | Artifact | Execution | Comparison |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| argc | Debug | 0x1dc7 / 0x26a8 / 0x81f8 | 0x1690 → 0x20e0 | 0x2195 / 0x8170 | passed | failed | failed | not run | not run | not run | not run | not run |
| argc_none | Debug | 0x1dc7 / 0x26a8 / 0x81f8 | 0x1690 → 0x20e0 | 0x2195 / 0x8170 | passed | failed | failed | not run | not run | not run | not run | not run |
| argv | Debug | 0x1e37 / 0x2718 / 0x8200 | 0x1700 → 0x2150 | 0x2205 / 0x8178 | passed | failed | failed | not run | not run | not run | not run | not run |
| argv_edges | Debug | 0x1ee7 / 0x27c8 / 0x8200 | 0x17b0 → 0x2200 | 0x22b5 / 0x8178 | passed | failed | failed | not run | not run | not run | not run | not run |
| cleanup | Debug | 0x1eb7 / 0x2798 / 0x8228 | 0x1780 → 0x21d0 | 0x2285 / 0x8188 | passed | failed | failed | not run | not run | not run | not run | not run |
| globals | Debug | 0x1de7 / 0x26c8 / 0x81f8 | 0x16b0 → 0x2100 | 0x21b5 / 0x8170 | passed | failed | failed | not run | not run | not run | not run | not run |
| puts | Debug | 0x1dc7 / 0x26a8 / 0x8200 | 0x1690 → 0x20e0 | 0x2195 / 0x8178 | passed | failed | failed | not run | not run | not run | not run | not run |
| return | Debug | 0x1db7 / 0x2698 / 0x81f8 | 0x1680 → 0x20d0 | 0x2185 / 0x8170 | passed | failed | failed | not run | not run | not run | not run | not run |
| argc | Release | 0x1d97 / 0x2678 / 0x81f8 | 0x1660 → 0x20b0 | 0x2165 / 0x8170 | passed | failed | failed | not run | not run | not run | not run | not run |
| argc_none | Release | 0x1d97 / 0x2678 / 0x81f8 | 0x1660 → 0x20b0 | 0x2165 / 0x8170 | passed | failed | failed | not run | not run | not run | not run | not run |
| argv | Release | 0x1d97 / 0x2678 / 0x8200 | 0x1660 → 0x20b0 | 0x2165 / 0x8178 | passed | failed | failed | not run | not run | not run | not run | not run |
| argv_edges | Release | 0x1d97 / 0x2678 / 0x8200 | 0x1660 → 0x20b0 | 0x2165 / 0x8178 | passed | failed | failed | not run | not run | not run | not run | not run |
| cleanup | Release | 0x1e37 / 0x2718 / 0x8228 | 0x1700 → 0x2150 | 0x2205 / 0x8188 | passed | failed | failed | not run | not run | not run | not run | not run |
| globals | Release | 0x1d97 / 0x2678 / 0x81f8 | 0x1660 → 0x20b0 | 0x2165 / 0x8170 | passed | failed | failed | not run | not run | not run | not run | not run |
| puts | Release | 0x1d97 / 0x2678 / 0x8200 | 0x1660 → 0x20b0 | 0x2165 / 0x8178 | passed | failed | failed | not run | not run | not run | not run | not run |
| return | Release | 0x1d97 / 0x2678 / 0x81f8 | 0x1660 → 0x20b0 | 0x2165 / 0x8170 | passed | failed | failed | not run | not run | not run | not run | not run |

The comparator's per-row `result.json` retains the complete structured diagnostic, including imports, call edges, unwind metadata, file offset, bytes and table evidence. The primary Debug constructor runner calls at RVA `0x15f0` and returns to `0x15f2`. The Release RVAs are `0x15c0` and `0x15c2`. The original constructor lists use a sentinel header in immutable `.text`, DIR64 entries for `register_frame_ctor` and, for cleanup, `setup`. [Regression assertions](../../test_native_differential.py)

The SDK-free forward-call fixture changes the current slot after the load and later slots before their loads. Its single-entry initializer calls a guest helper that writes the first home slot and returns the low four bits of its entry RSP. The initializer resumes, checks for the expected value of eight and adds the marker from its home slot to the visit count. Exit 42 requires that count to be one. The fixture also checks callback order, a tail transfer, register and stack sentinels, last error and the outer attach reason. [Focused PE](../../../fixtures/executable-forward-call.s) · [Bounded call design](../../../../docs/program-architecture.md#bounded-indirect-calls-through-pointer-tables)

Windows Server 2022, pinned Wine 8 and the standalone ARM64 translation returned 42 with empty stdout and stderr for PE SHA-256 `075cc462472df820b34a960c00f890d855c17411c670014bcf24f9402aa09452`. ARM64 produced the same result at a guest base offset by `0x30000000`. Two managed processes using the same artifact at base `0x10000000` each returned 42 in both the unoptimized and O2 runs. [Windows reference observation](https://github.com/RecastIR/forge/actions/runs/45879006669/job/140118342619) · [Rebased executable test](../../../integration/test_executable.py) · [Managed-process test](../../../integration/test_process.py)

### Critical-section lifecycle and the original destructor helper

MinGW-w64 v10 initializes `__mingwthr_cs` on loader process attach. On detach the key-destructor helper enters before loading the list head and leaves even when that head is null. Process detach then frees any nodes, clears the separate initialization flag and deletes the object. All sixteen PEs have five direct address calculations for the object. The add/remove, destructor and TLS paths pass this address to the four APIs. List links and the initialized flag occupy separate storage. At RVA `0x124a` the CRT explicitly calls the dynamic initializer with reason 2 (`DLL_THREAD_ATTACH`), which walks the initializer range. Loader process attach and detach still require PE TLS delivery. [MinGW TLS dispatch](https://github.com/mingw-w64/mingw-w64/blob/v10.0.0/mingw-w64-crt/crt/tlssup.c) · [Key destructors](https://github.com/mingw-w64/mingw-w64/blob/v10.0.0/mingw-w64-crt/crt/tlsthrd.c) · [CRT startup](https://github.com/mingw-w64/mingw-w64/blob/v10.0.0/mingw-w64-crt/crt/crtexe.c)

At baseline `afac1889`, all sixteen originals stopped at the seven-byte `48 ff 25 disp32` Leave epilogue in `__mingwthr_run_key_dtors.part.0`. The startup regression runs PE-entry recovery on each unchanged input and observes the successful binding before ordered publication. It checks the helper RVA, jump start and end, IAT slot, `LeaveCriticalSection` identity and absence of a linker thunk. The startup comparator verifies all sixteen producer hashes and their existing Wine publications.

At `6b9ebbc`, the missing `TlsGetValue` binding stopped every original at the helper’s `CALL RBP` (`ff d5`). Discovery had admitted the `LeaveCriticalSection` epilogue. The ordered call scan stopped ahead of its publication.

### Win32 dynamic TLS

The explicit-entry AMD64 SDK oracle ran four fresh processes per backend from PE SHA-256 `b7f99e301a5d84fe483a3b2588e2e6fd19785c6d3879cd4f313de352d1fde207`. Both Windows Server 2022 build 20348 and pinned Wine 8 returned full exit status `0x71a2902a` and empty stderr in every scenario. Get cleared LastError for zero and nonzero reads. Get and Set accepted the tested freed slots and unallocated expansion slots. A valid Free cleared the slot, a second Free returned zero and error 87, and reallocation yielded a fresh zero. The worker used its caller’s index and read its own value independently. Windows issued 1,086 successful allocations before exhaustion and Wine issued 1,087. The exhaustion sentinel was `0xffffffff` with error 8 on Windows and 259 on Wine. The comparator retains raw indices, checks exact values, BOOL results and LastError, and applies Wine’s two exhaustion errors to the Windows baseline. The build with pinned MSVC `14.44.35207` and Windows SDK `10.0.26100.0` reproduced the same PE hash and both backends matched their reference results. [Runtime contract](../../../../docs/runtime-architecture.md#managed-win32-dynamic-tls) · [Windows capture](https://github.com/RecastIR/forge/actions/runs/46749561117/job/143009148672) · [Wine capture](https://github.com/RecastIR/forge/actions/runs/46749561117/job/143009440079)

Two focused PEs exercise ordinary IAT calls, the RBP-loaded import and the direct `TlsFree` tail. Their caller and initializer verify the shared TLS values, stack and nonvolatile state, full-width value transport, and checked access through a heap pointer retrieved from TLS. The caller checks that an out-of-range index yields zero and LastError 87, then continues the lifecycle. Both PEs returned 42 with empty streams on pinned Wine and standalone ARM64. The ARM64 process harness verified the artifact’s actual base and full guest return value of 42 at `0x140000000` and `0x170000000`. The Windows Server 2022 reference gate checks the same producer PEs for status 42 and empty streams. [Assembly](../../../fixtures/executable-dynamic-tls.s) · [Executable tests](../../../integration/test_executable.py)

| Focused PE | SHA-256 |
| --- | --- |
| `executable-dynamic-tls.exe` | `9f1823eff8b1e6f4e588cfff9579b88dfebf8a22836b71573dc6d9c558c8fdab` |
| `executable-dynamic-tls-abi.exe` | `e06e45b8ac916c17db3c7b910fd1a1c31d545800ef704454eede4be1b0de47f9` |

At the dynamic TLS revision, the unchanged startup PEs bind `TlsGetValue` during discovery and publish it in the ordered recovery scan, followed by the register call to `GetLastError`. On the nonempty-list path the helper loads a destructor from `[RBX+8]` and invokes it through `CALL RAX` (`ff d0`). Every input reports `LIFT_UNSUPPORTED_CONTROL_FLOW` with `unsupported register call: unproven forward loop` at that call. The `LeaveCriticalSection` tail is still bound during discovery at the TLS call RVA plus `0x2f`, through an IAT slot `0x18` before the TLS slot. Ordered recovery stops before publishing that tail. [Regression assertions](../../test_native_differential.py)

| Fixture | TLS IAT slot | Debug RBP load / TLS call | Debug blocker | Release RBP load / TLS call | Release blocker |
| --- | --- | --- | --- | --- | --- |
| argc | `0x81b0` | `0x1f96` / `0x1faa` | `0x1fc1` | `0x1f66` / `0x1f7a` | `0x1f91` |
| argc_none | `0x81b0` | `0x1f96` / `0x1faa` | `0x1fc1` | `0x1f66` / `0x1f7a` | `0x1f91` |
| argv | `0x81b8` | `0x2006` / `0x201a` | `0x2031` | `0x1f66` / `0x1f7a` | `0x1f91` |
| argv_edges | `0x81b8` | `0x20b6` / `0x20ca` | `0x20e1` | `0x1f66` / `0x1f7a` | `0x1f91` |
| cleanup | `0x81d8` | `0x2086` / `0x209a` | `0x20b1` | `0x2006` / `0x201a` | `0x2031` |
| globals | `0x81b0` | `0x1fb6` / `0x1fca` | `0x1fe1` | `0x1f66` / `0x1f7a` | `0x1f91` |
| puts | `0x81b8` | `0x1f96` / `0x1faa` | `0x1fc1` | `0x1f66` / `0x1f7a` | `0x1f91` |
| return | `0x81b0` | `0x1f86` / `0x1f9a` | `0x1fb1` | `0x1f66` / `0x1f7a` | `0x1f91` |

All 16 original producer identities and reference publications verified. All 16 failed full recovery and translation at the recorded destructor call. Native build, publication, artifact verification, execution and comparison did not run. Completed native startup comparisons remain **0/16**. `TlsGetValue` is the only load-time catalogue classification that changed. The original import descriptors, symbols, IAT slots, branch proofs, initializer tables, bounded calls, prior tails, loader TLS records and exception metadata were preserved. Eager binding, loader TLS admission and exception publication still apply. Task 13.3 remains open and Task 13.4 stays gated.

### Caller-proven TLS reason

All sixteen original startup inputs verified against their producer SHA-256 manifests and preserved reference publications. In every input the guarded register call at RVA `0x124a` is the sole admitted guest transfer to the dynamic TLS initializer. The CRT loads a relocated pointer at `0x1231`, dereferences it at `0x1238`, tests RAX, and skips the call when it is null. On the call path `xor r8d,r8d` at `0x1240`, `mov edx,2` at `0x1243` and `xor ecx,ecx` at `0x1248` precede `call rax`. The existing pointer proof checks both read-only DIR64 fields. In Debug and Release `argc` they are at `0x4380` and `0x4000`. Only the EDX definition contributes to the reason comparison.

The callee first checks a writable DWORD through RAX and conditionally stores 2. Both paths preserve EDX. Its `cmp edx,2; je` selects the initializer-range path. The omitted fallthrough starts with `cmp edx,1; je` and can call the TLS dispatcher at callee offset `+0x70`. The earlier pseudo-relocator signed-JLE proof and both initializer tables remain in the results. Neither table admits the TLS initializer. The TLS directory separately lists the initializer and the detach callback. Selecting the initializer independently with unknown inputs restores both reason checks and the TLS key-destructor path. The independent probe again fails at its unresolved destructor call. Loader detach can also reach the dispatcher through the second callback. The writable destructor list supplies no input to this analysis. [Startup regressions](../../test_native_differential.py)

The focused producer PE has SHA-256 `26fd4ddb8b09734dd31c8daee9467ef47d84713f1f5e60b2621e43a3adda97bc`. Its callee conditionally writes 75 and reads it back on the selected branch. The caller then writes the byte `K` to stdout and exits 42. The pinned Wine image (`sha256:7a63784d0811417bcbc410e78069213ca252ce23455dc18f9d689329acd3b367`) produced that exit status, exactly one stdout byte and empty stderr. Baseline and optimized ARM64 executables at guest bases 0x140000000 and 0x180000000 matched all three observations. Windows Server 2022 verified the same producer hash, returned 42, wrote the single byte `0x4b` to stdout and left stderr empty. The full pinned Wine run on Apple Silicon also reported an auxiliary-carry mismatch in the separate `executable-cmp16mi.exe` fixture. [Windows Server reference](https://github.com/RecastIR/forge/actions/runs/46785023980/job/143143774180) · [Source fixture](../../../fixtures/executable-call-input.s) · [Executable comparisons](../../../integration/test_executable.py) · [Wine host and flag differences](../../README.md#troubleshooting-and-ci)

| Fixture | PE | Producer SHA-256 prefix | Callee RVA | CMP / JE | Selected / omitted RVA | Next failure RVA |
| --- | --- | --- | --- | --- | --- | --- |
| argc | Debug | `e2192c63caae` | `0x1690` | `0x16a8` / `0x16ab` | `0x16c0` / `0x16ad` | global dtors, `0x1598` |
| argc_none | Debug | `e2192c63caae` | `0x1690` | `0x16a8` / `0x16ab` | `0x16c0` / `0x16ad` | global dtors, `0x1598` |
| argv | Debug | `591c6da56b87` | `0x1700` | `0x1718` / `0x171b` | `0x1730` / `0x171d` | global dtors, `0x1608` |
| argv_edges | Debug | `f7b0cc0dd5f6` | `0x17b0` | `0x17c8` / `0x17cb` | `0x17e0` / `0x17cd` | global dtors, `0x16b8` |
| cleanup | Debug | `41d30e8ae2b6` | `0x1780` | `0x1798` / `0x179b` | `0x17b0` / `0x179d` | global dtors, `0x1688` |
| globals | Debug | `c2681f686e7b` | `0x16b0` | `0x16c8` / `0x16cb` | `0x16e0` / `0x16cd` | global dtors, `0x15b8` |
| puts | Debug | `bd847aba6bf4` | `0x1690` | `0x16a8` / `0x16ab` | `0x16c0` / `0x16ad` | global dtors, `0x1598` |
| return | Debug | `2523cee47c54` | `0x1680` | `0x1698` / `0x169b` | `0x16b0` / `0x169d` | global dtors, `0x1588` |
| argc | Release | `d21038a0b109` | `0x1660` | `0x1678` / `0x167b` | `0x1690` / `0x167d` | global dtors, `0x1568` |
| argc_none | Release | `d21038a0b109` | `0x1660` | `0x1678` / `0x167b` | `0x1690` / `0x167d` | global dtors, `0x1568` |
| argv | Release | `2fd52569d514` | `0x1660` | `0x1678` / `0x167b` | `0x1690` / `0x167d` | global dtors, `0x1568` |
| argv_edges | Release | `02bbf231f7ce` | `0x1660` | `0x1678` / `0x167b` | `0x1690` / `0x167d` | main, MOVQ, `0x27cb` |
| cleanup | Release | `b21f9d124027` | `0x1700` | `0x1718` / `0x171b` | `0x1730` / `0x171d` | global dtors, `0x1608` |
| globals | Release | `1f58c91ff59d` | `0x1660` | `0x1678` / `0x167b` | `0x1690` / `0x167d` | global dtors, `0x1568` |
| puts | Release | `82348ee039f5` | `0x1660` | `0x1678` / `0x167b` | `0x1690` / `0x167d` | global dtors, `0x1568` |
| return | Release | `e00d57c4d6e9` | `0x1660` | `0x1678` / `0x167b` | `0x1690` / `0x167d` | global dtors, `0x1568` |

The fifteen global-destructor failures are `LIFT_UNSUPPORTED_CONTROL_FLOW` at an indirect `CALL RAX` in the independently registered `__do_global_dtors` callback. This is a different body from the TLS key-destructor helper. Release `argv_edges` reports `LIFT_UNSUPPORTED_PREFIX` at `66 48 0f 6e c7` in `main`. For every row, reference verification passed, recovery and translation failed, and native build, publication, artifact verification, execution and comparison did not run. Native startup comparisons remain **0/16**. Task 13.3 remains open and Task 13.4 remains gated.

### Persistent destructor cursor

All sixteen original startup inputs verified against their producer SHA-256 manifests and preserved Wine reference publications. This matrix supersedes the next-failure column of the [caller-proven TLS reason matrix](#caller-proven-tls-reason). Each PE registers `__do_global_dtors` through `_onexit`. In every input its GCC loop has the same shape:
- It loads a writable cursor cell into RAX and loads a slot through RAX.
- It tests the slot and branches 0x22 bytes forward to the exit on NULL.
- After a five-byte NOP, it calls RAX.
- After a returning call, it reloads the cell, advances it by eight through RDX, loads the next slot, stores RDX and branches back to the CALL while the slot is nonzero.

The cell holds a DIR64 pointer to the qword after the `-1` header of `__DTOR_LIST__` at the end of immutable `.text`. That qword is the NULL terminator, so every initial list is empty. [Bounded call design](../../../../docs/program-architecture.md#bounded-indirect-calls-through-pointer-tables)

Fifteen inputs now record a cursor proof in `bounded_calls`: `cursor_cell_rva`, equal `first_rva` and `terminator_rva`, a `last_rva` eight bytes later, `pointer_load_rva` thirteen bytes before the CALL, and no initial targets. With no admitted target the CALL stays terminal. Its loop update is never decoded, and the range up to the NULL exit stays protected. A reached CALL would raise a guest control fault, but the guest only reaches it if the immutable terminator changes. Recovery then advances to the pseudo-relocator. Its call to the stack probe `___chkstk_ms` is the next blocker, already listed in `unresolved_calls`. The probe has no unwind record, so recovery treats it as an inferred leaf, and its first instruction pushes RCX. The diagnostic is `LIFT_UNSUPPORTED_CONTROL_FLOW` with "inferred leaf modifies RSP".

Release `argv_edges` still stops at the MOVQ `66 48 0f 6e c7` in `main` (`LIFT_UNSUPPORTED_PREFIX`) before recovery reaches the registered destructor helper. It records no cursor row. In every row:
- reference verification passed;
- recovery and translation failed;
- native build, publication, artifact verification, execution and comparison did not run.

Native startup comparisons remain **0/16**. Task 13.3 remains open and Task 13.4 remains gated. The stack probe, the Release MOVQ and the linked TLS key-destructor list reached through the independently selected TLS initializer remain follow-up work. [Startup regressions](../../test_native_differential.py)

| Fixture | PE | Producer SHA-256 prefix | Cursor CALL / cell / terminator | Next failure |
| --- | --- | --- | --- | --- |
| argc | Debug | `e2192c63caae` | `0x1598` / `0x3010` / `0x27a0` | relocator `0x1a20`, CALL `0x1a79` → stack probe `0x25e0` |
| argc_none | Debug | `e2192c63caae` | `0x1598` / `0x3010` / `0x27a0` | relocator `0x1a20`, CALL `0x1a79` → stack probe `0x25e0` |
| argv | Debug | `591c6da56b87` | `0x1608` / `0x3020` / `0x2820` | relocator `0x1a90`, CALL `0x1ae9` → stack probe `0x2650` |
| argv_edges | Debug | `f7b0cc0dd5f6` | `0x16b8` / `0x3010` / `0x28d0` | relocator `0x1b40`, CALL `0x1b99` → stack probe `0x2700` |
| cleanup | Debug | `41d30e8ae2b6` | `0x1688` / `0x3010` / `0x2898` | relocator `0x1b10`, CALL `0x1b69` → stack probe `0x26d0` |
| globals | Debug | `c2681f686e7b` | `0x15b8` / `0x3020` / `0x27c0` | relocator `0x1a40`, CALL `0x1a99` → stack probe `0x2600` |
| puts | Debug | `bd847aba6bf4` | `0x1598` / `0x3010` / `0x27b0` | relocator `0x1a20`, CALL `0x1a79` → stack probe `0x25e0` |
| return | Debug | `2523cee47c54` | `0x1588` / `0x3010` / `0x2790` | relocator `0x1a10`, CALL `0x1a69` → stack probe `0x25d0` |
| argc | Release | `d21038a0b109` | `0x1568` / `0x3010` / `0x27a0` | relocator `0x19f0`, CALL `0x1a49` → stack probe `0x25b0` |
| argc_none | Release | `d21038a0b109` | `0x1568` / `0x3010` / `0x27a0` | relocator `0x19f0`, CALL `0x1a49` → stack probe `0x25b0` |
| argv | Release | `2fd52569d514` | `0x1568` / `0x3020` / `0x2800` | relocator `0x19f0`, CALL `0x1a49` → stack probe `0x25b0` |
| argv_edges | Release | `02bbf231f7ce` | not reached | main, MOVQ, `0x27cb` |
| cleanup | Release | `b21f9d124027` | `0x1608` / `0x3010` / `0x2878` | relocator `0x1a90`, CALL `0x1ae9` → stack probe `0x2650` |
| globals | Release | `1f58c91ff59d` | `0x1568` / `0x3020` / `0x27c0` | relocator `0x19f0`, CALL `0x1a49` → stack probe `0x25b0` |
| puts | Release | `82348ee039f5` | `0x1568` / `0x3010` / `0x27a0` | relocator `0x19f0`, CALL `0x1a49` → stack probe `0x25b0` |
| return | Release | `e00d57c4d6e9` | `0x1568` / `0x3010` / `0x2790` | relocator `0x19f0`, CALL `0x1a49` → stack probe `0x25b0` |

### Focused imported tail transfers

The SDK-free returning PE saves and restores RBX and RSP before jumping directly through the `WriteFile` IAT slot. The fifth argument is NULL with nonzero qwords on both sides. The caller checks the service result, the written byte count and RBX. It also invokes a singleton initializer, forwards two registration origins through one `_onexit` wrapper, and dispatches cleanup through a `_cexit` tail. Success prints `WC` and exits 42. The terminal PE prints `W` and exits 57 before its caller can print `C`. A third PE exits from the second registered callback with the same result. These observations have separate reference and standalone tests. The native probes also cover rebasing, a checked buffer fault, a stack pivot and a clobbered nonvolatile. [Assembly](../../../fixtures/executable-import-tail.s) · [Reference and ARM64 cases](../../../integration/test_executable.py) · [Managed outcomes](../../../integration/test_process.py)

The stack-forwarding PE calls a wrapper that jumps to `msvcrt.dll!__getmainargs`. Its caller passes a pointer to a read-only zero DWORD as the fifth argument. After the service returns, the caller checks the result and the newly written argument count before returning 42. Standalone variants exercise a null fifth argument and the equivalent direct import call. In both forms, rewriting its high DWORD to the original value succeeds, and replacing it with all ones faults at the resulting guest VA. Writing only the low DWORD of an uninitialized slot faults on the first uninitialized stack byte. The original 16 startup inputs were also rerun with these checks and each reached the then-missing `__setusermatherr` binding. [Assembly](../../../fixtures/crt-argv-strlen.s) · [Executable regressions](../../../integration/test_executable.py)

### Focused VirtualQuery probes

Windows Server 2022 build 20348 and pinned Linux amd64 Wine 8 each ran 40 children and captured 89 marked calls using manifest SHA-256 `a091c6643139d839b7bbc2ea58dda719d4c1a527f18ca5916edcd4d2f2c757a8`. All children returned 42 with empty stderr. The source-level observer exercises failing pointers, free address space and buffers created with reference-only allocation APIs. Its shared measurement function calls through IAT RVA 0x2180 at RVA 0x14f9. Each assembly marker is written after a returning indirect call, immediate last-error capture and full-width result capture. The exit path checks the stack canary. The address-only control observes a bound function identity and returns 42. The native tests compare all 39 assembly call records and the address-only control against Windows at guest bases 0x140000000 and 0x180000000. [Assembly](../../../fixtures/executable-virtual-query.s) · [Reference C probe](../../../fixtures/virtual-query-reference.c) · [Runtime contract and raw evidence](../../../../docs/runtime-architecture.md#managed-windows-x64-virtualquery)

| Producer PE | SHA-256 | VirtualQuery call sites / IAT RVA |
| --- | --- | --- |
| executable-virtual-query.exe | `2aa48f80e1b98b9691cfb39db36383778dc62b6674188d8932661a0aa1621377` | 20, 0x10a3 through 0x1fca / 0x3078 |
| executable-virtual-query-transitions.exe | `c9f3242296b57a1be839f880915419059b4ee5cba8c7a2820e5357e2b6819791` | 0x10a3, 0x1191, 0x1257, 0x131d, 0x13ed, 0x14db, 0x15ab / 0x2088 |
| executable-virtual-query-headers.exe | `253ed2f5ac7485432765dbe2824b3c96d7598936a972f1dc38ab99bc960018da` | 0x20a3, 0x2169 / 0x4078 |
| executable-virtual-query-gap.exe | `8d39edb5a98a69854b68412702a506519070f0d256c1ee57970843ad0078bae2` | 0x20a3, 0x2169 / 0x4078 |
| executable-virtual-query-short.exe | `cc70b41bb7034cc8899e9ef1471fba0557fc338d9050dc9ce83a6ff7ab80098b` | 0x10a5, 0x117d, 0x1254 / 0x2078 |
| executable-virtual-query-sparse.exe | `4461d596233c2f5d98651d56c24e21813d06c84ba3cac642f7c56f5d68938884` | 0x10a5, 0x11c5, 0x128d, 0x13ad, 0x1473 / 0x2078 |
| executable-virtual-query-address.exe | `36d3a6f1461388131579414a991e5ce7b99a624b318ad75c1a50d70bf34b30be` | 0 calls / 0x2038 |
| virtual-query-reference.exe | `e77e21bf20083904a4005876d42afd215339adbb9cbc743b0378e44df587ac02` | 0x14f9 / 0x2180 |

The short probe places one output in a zero-fill section larger than Forge’s backing limit and a second over a live pointer spill. Both platforms return zero with error 24 at length 47. At length 0x10000002f Windows returns zero with error 998 and Wine returns 48. The sparse probe puts the 48-byte result at the end of one writable section. Increasing the length from 48 to 49 changes the next section’s first page from WRITECOPY to READWRITE on Windows. Wine continues to report WRITECOPY. These two image-output records capture the preceding sentinel and the full result. The trailing sentinel belongs to the stack capture buffer so translated code can query the adjacent page without selecting byte backing for it. Both platforms report a one-page WRITECOPY region for the clean page following a DIR64 relocation in the same section. [Windows and Wine capture](https://github.com/RecastIR/forge/actions/runs/46096825895)


### VirtualProtect reference comparisons

The SDK-free observer runs 45 independent processes per reference backend. Each writes seven little-endian DWORDs covering page size, initial protection, BOOL, old protection, last error and two post-call page protections. In case 44 the final field records the old protection from a second call on the first call’s pristine output page. Windows preserves the DWORD and reports error 87 for the zero-length request. The second call returns old protection 4. Wine succeeds on the first call and reports old protection 8 on the second. Rejected requests distinguish a preserved sentinel from a published `PAGE_NOACCESS`. Windows and Wine both measure a 4096-byte page. The Windows captures establish the initial copy-on-write protection and the effects of writing a page or probing an aliased output DWORD. The runtime uses the Windows results for the cases where Wine differs. The C observer itself stops at Forge entry discovery and imports separate allocation and query services for its setup. [Probe source](../../../fixtures/virtual-protect-reference.c) · [All reference values](../../reference/virtual-protect.json) · [Windows observation log](https://github.com/RecastIR/forge/actions/runs/45911091982/job/140222678936)

| Focused PE | Producer SHA-256 | Observed behavior |
| --- | --- | --- |
| `virtual-protect-reference` | `2ac360041e9b05bfa5f6294b5088c02bc2430935aa9e2b7f312227d3ceb19b42` | Windows and Wine return 42 with 28 bytes on stdout and empty stderr for each case. |
| `executable-virtual-protect` | `d1587e321c54d8ded4efffe05322370a492bccdf03229841a645954f7cf4dfd5` | Stack output, unaligned request spanning two pages, independent neighboring access, writable restoration and preserved registers. Exit 42 with empty streams. |
| `executable-virtual-protect-fresh` | `672f22c70e7049dae862fe2ff1c642f584ae7c3c028f547e8140433fba9921a5` | A pristine writable image page reports old 8. Restoration reports old 2, and the subsequent write succeeds. Exit 42 with empty streams. |
| `executable-virtual-protect-origin` | `aa8f3ba912620ae6da153ed1d505d34421db036eb4d8523350667296aeb06038` | After a guest write, the encoded old protection yields exit 42 on Windows and ARM64, 46 on Wine. Empty streams. |
| `executable-virtual-protect-errors` | `d10286a68bc542ce8d0dcabec21a5a8ba7351235278a716e0c5426aacc451b85` | Ten cases emit 124 stdout bytes, with exit 42 and empty stderr. ARM64 matches the Windows records, including successful protection of the output itself. |
| `executable-virtual-protect-denied` | `739c4ac1fa0ea00281d8ea74a80e0a6d60823a283bb9e39dd02090c563a05804` | Store after read-only protection. Windows exits with access violation `0xc0000005` and empty streams. Wine reports the fault through its debugger. ARM64 exits 125 with a guest write-permission fault on stderr. |
| `executable-virtual-protect-sections` | `8e45ff46a5c492b48523858ea7c468e45d0459b72dca67844744298673a62b2d` | A two-byte request crosses adjacent writable PE sections. |
| `executable-virtual-protect-dynamic` | `0063a9cb5f93f628b0cb9a0a46a8799762e82c520333ee38209c374c192b004c` | The same request reads its size from writable guest data. |
| `executable-virtual-protect-split` | `021665696ddcd7eaf2e0297338b5436b1a326ddc6ae57f25abd97c9108c87ac2` | The old-protection DWORD crosses the section boundary. Only the first section is referenced by guest instructions. |

The focused native regressions additionally cover checked adapter output, read-modify-write, atomic exchange, protected IAT, immutable data, executable promotion, guard requests and a second guest load base. The managed harness executes two independent occurrences from one artifact at O0 and O2. The Windows and Wine jobs validate the same producer manifest before execution. [ARM64 executable tests](../../../integration/test_executable.py) · [Process isolation tests](../../../integration/test_process.py) · [Supported transitions and ownership](../../../../docs/runtime-architecture.md#managed-guest-page-protection)

### CMP16mi acceptance and remaining compatibility work

The SDK-free executable reads the DOS header via a relocated pointer, an unaligned writable word through an indexed address, an unaligned stack word and two immutable words. Its branches consume comparison flags. Stdout records five pairs of SETO and LAHF bytes, including AF, and status 42 requires the register and memory sentinels to survive. The standalone native test repeats the run at an alternate base. Windows Server 2022 and the pinned Linux amd64 Wine job exercise the macOS producer’s PE. [Assembly](../../../fixtures/executable-cmp16mi.s) · [Executable regression](../../../integration/test_executable.py)

The ARM64 observations were `00 46 01 12 01 87 00 12 00 86`, empty stderr and exit 42. Running the same PE under pinned Wine 8 on Apple Silicon Docker returned `00 46 01 02 01 87 00 02 00 86`. The differing bit is AF for `0x8000 - 0x7fff` and `0x1330 - 0x1201`. Keep this host result distinct in reference reports and use the native Linux amd64 Wine producer for the regression gate. [Wine reference environments](../../README.md#troubleshooting-and-ci)

A successful scalar read requires both bytes to fit one readable mapping. Two readable adjacent mappings yield terminal `FORGE_RT_UNSUPPORTED`, status `FORGE_RT_OK` and an empty fault payload. An inaccessible second byte yields a read fault at that guest address. The managed test observes a service marker on each successful branch and its absence on both terminal paths. Successful cross-mapping access belongs in the shared guest-memory implementation for all applicable scalar operations. [Memory contract](../../../../docs/runtime-architecture.md) · [Boundary regression](../../../integration/test_process.py)

| Outstanding item | Disposition |
| --- | --- |
| Startup metadata triggering standard-handle capture (P3) | Defer until the launcher exposes richer configuration. |
| Full Unicode startup titles and Windows ANSI code pages | Defer conversion support and retain call-time rejection of unsupported input. |
| General FILE allocation, console/device output, stream modes and explicit flush services | Deferred beyond the redirected legacy stdout/stderr subset. |
| Wine `_onexit` allocation exhaustion | Parity remains unverified. |
| PE TLS initialization and callbacks | Separate loader task covering template copying, index publication and pre-entry callbacks. |
| TLS storage, thread attach/detach and destructors | Deferred with TEB/TLS lifecycle support. |
| Missing Windows and CRT services | Future compatibility tasks include `__C_specific_handler`, `signal` and `fprintf` (a separate variadic entry point). Further narrow conversions, floating-point, locale and wide formatting are deferred. |
| CRT math-error delivery | `__setusermatherr` registration only. Delivery needs an admitted producer with proven callback targets, the `_exception` argument layout, an integer return contract and dispatch. |
| GUI CRT error reporting | Detect required GUI routing at `_amsg_exit`. The message-box backend is deferred. |
| Guest exception delivery and SEH | Separate exception-delivery task. |
| Scalar reads across adjacent readable mappings | Separate shared guest-memory task. |
| Dynamic code modification, JIT and self-modifying code | Future compiler/runtime research. |
| Guard pages and full copy-on-write memory | Deferred pending exception delivery and shared/private backing semantics. |
| Nonempty pseudo-relocation lists | Add a future integrated execution case. The original sixteen all take the empty-list path. |
| Immutable and executable page protection changes | Deferred. Retain the reviewed boundary, allocation/retry and access-order tests when extending coverage. Measure repeated checked-write walks before optimizing page tracking. |
| Broader Windows memory queries | General free, reserved, synthetic and uncertain loader-owned regions remain outside the bounded image query. Version 7 describes verified reserved padding after PE headers. |
| General dynamic indirect calls | Future compiler research. Arbitrary register calls still require target and path evidence. |

### Conventional startup responsibilities

| Responsibility | Current result for the selected configuration |
| --- | --- |
| Translate instructions in the executable | Forge lifts the observed repeat store, direction flag operations, aligned 64-bit interlocked operations and primary-thread TIB self read. Recovery also handles a direct linker import thunk and the proved guarded callback load. Managed executable artifacts preserve the imported-function address in R12 and guard its call through the loop. |
| Initialize the PE and its primary thread | The runtime provides process parameters, guest stack bounds and isolated mappings. The PE additionally needs a TLS template and index, followed by the two process-attach callbacks before entry. The callbacks enter a critical-section lifecycle. A successful dry recovery of a callback target does not execute a loader callback. |
| Call the external Windows CRT | There are typed adapters for a bounded argument/heap/byte subset and four writable data exports. MSVCRT can call recovered guest initializers from bounded tables. The exit path can run admitted guest termination handlers in the managed process. The process retains a registered math-error handler VA without calling it. The full CRT still has unrecovered dependencies. |
| Deliver guest exceptions | The compiler reports validated entry scope, filter, handler import and continuation evidence. Running the filter on a guest exception requires the guest fault PC, exception context, guest stack unwinding and continuation. The current process fault result terminates the run. |
| Print through stdio | `puts` remains a required external MSVCRT symbol in its own fixture. The primary fixture already imports `__iob_func`, `fprintf`, `fwrite` and `vfprintf` for CRT paths. The process owns the legacy streams used by `fwrite`, `puts` and bounded `vfprintf`. The independent `fprintf` import still needs a variadic entry point. |

Exception delivery would require preserving the faulting guest instruction, registers and stack across nested calls. TLS initialization and CRT lifetime services remain separate prerequisites. Task 13.4 stays gated on all 16 native comparisons.

These commands inspect the exact primary input and attempt a native build from the repository root on Apple Silicon.

```sh
build/dev/forge inspect build/fixtures/windows-x64/debug/crt_argc.exe --format json
build/dev/forge analyze build/fixtures/windows-x64/debug/crt_argc.exe --functions --format json
build/dev/forge lift build/fixtures/windows-x64/debug/crt_argc.exe --executable \
    --diagnostics-format json --output build/dev/crt-argc
```

The standalone comparator supplies `"hello world"` and `forge` as the two arguments to the published `translated` executable and captures both output streams. It exits unsuccessfully when any stage fails. [Comparator](../../startup.py)

To reproduce the portion that executes natively, build the SDK-free register-call fixture from the Forge root. With the pinned LLVM 23.1.5 tools its PE SHA-256 is `cb23619ce1f1c3205f7aad174bd90697699d364630635ea0b0b3b66d57fa61e6`.

```sh
make fixtures
build/dev/forge lift build/dev/fixtures/Debug/executable-import-register.exe --executable \
    --diagnostics-format json --output build/dev/import-register
build/dev/import-register
test "$?" -eq 42
```

To reproduce the initializer and filter registration comparisons on an ARM64 Mac with the pinned Wine image and the dev build, run the executable reference suite and the native executable tests. The native tests also cover rebasing and fault behavior.

```sh
make fixtures
./tools/test-forge.sh --executable-reference
ctest --test-dir build/dev -C Debug -R '^native_(executable|console)$' --output-on-failure
```
