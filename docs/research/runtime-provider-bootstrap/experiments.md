# Bounded feasibility experiments

## Scope, files and provenance

Supporting evidence for [RTP.1](../runtime-provider-bootstrap-research.md).

The script [`runtime_provider_probe.py`](runtime_provider_probe.py) is an explicit research reproducer. It accepts existing source/toolchain paths, verifies the two clean source checkouts against exact commits, writes generated files only beneath its requested output directory, performs no downloads and has no production integration. It does not execute Windows binaries. The [evidence manifest](experiment-evidence.json) is retained; cloned sources, archives, generated objects, executables, DLLs and import libraries are not tracked. The evidence JSON records source hashes, every final PE hash, metrics and native observations. The reproducer writes raw command transcripts and `llvm-readobj` reports into its requested output directory.

Pinned sources actually used:

| Input | Version / commit | Evidence |
|---|---|---|
| musl scalar implementations | v1.2.5, `0784374d561435f7c787a555aeab8ede699ed298` | [memcmp](https://github.com/ifduyue/musl/blob/0784374d561435f7c787a555aeab8ede699ed298/src/string/memcmp.c), [strcmp](https://github.com/ifduyue/musl/blob/0784374d561435f7c787a555aeab8ede699ed298/src/string/strcmp.c), [fabs](https://github.com/ifduyue/musl/blob/0784374d561435f7c787a555aeab8ede699ed298/src/math/fabs.c), [fmax](https://github.com/ifduyue/musl/blob/0784374d561435f7c787a555aeab8ede699ed298/src/math/fmax.c) |
| MinGW onexit-table implementation | v12.0.0, `819a6ec2ea87c19814b287e21d65e0dc7f05abba` | [implementation](https://github.com/mingw-w64/mingw-w64/blob/819a6ec2ea87c19814b287e21d65e0dc7f05abba/mingw-w64-crt/misc/onexit_table.c), [table ABI declaration](https://github.com/mingw-w64/mingw-w64/blob/819a6ec2ea87c19814b287e21d65e0dc7f05abba/mingw-w64-headers/crt/corecrt_startup.h) |
| Portable toolchain | [LLVM-mingw 20240619 UCRT, Linux x86_64](https://github.com/mstorsjo/llvm-mingw/releases/tag/20240619); Clang 18.1.8 reports LLVM commit `3b5b5c1ec4a3095ab096dd780e84d7ab81f3d7ff` | Downloaded archive SHA256 `27d33157cc252c29ad6f777a96a0d94176fea1b534ff09b5071485def143b90e`; executable used from archive |
| Toolchain's bundled MinGW headers/libraries | `7c9cfe6708cafc83c14a2654308b2db62b126eae` | [release build pin](https://github.com/mstorsjo/llvm-mingw/blob/20240619/build-mingw-w64.sh); **different from the v12 source file tested above** |
| Native comparison platform | Linux x86_64, glibc 2.41; GCC Debian 14.2.0-19 | Recorded from environment and compiler invocation |

musl was fetched through the `ifduyue/musl` source mirror after the canonical release download returned HTTP 503. This is source-provenance disclosure, not a claim that the mirror is a new implementation. The upstream source files were not edited. All compiler definitions, linker flags and the native shim/harness are in the reproducer.

## Experiment 1: scalar source reuse and native host comparison

Four unchanged musl source files were compiled into separately named Linux functions and into ordinary Windows x64 COFF objects. The Linux harness compares the source implementation to dynamically linked host libc/libm calls using `-O2 -fno-builtin -fno-fast-math`; it uses host-owned buffers only. No guest address was forwarded to a native host API.

| Observation | Result |
|---|---|
| `memcmp`: all 65,536 one-byte pairs plus 392 offset/length cases | 65,928 sign comparisons match; exact return values also match for the 65,536 byte-pair cases |
| `strcmp`: all 65,536 one-byte, NUL-terminated string pairs | Sign and exact return values match for this host |
| `fabs`: 10 bit-pattern inputs | Result bits, errno and floating exception flags all match |
| `fmax`: all 100 ordered pairs from those 10 patterns | **20 differences** in result bits and/or FP exception observations |

The math set contains both zeros, ±1, both infinities, positive and negative minimum subnormal, a quiet NaN with payload, and a signaling NaN. The 20 `fmax` differences comprise one signed-zero ordering and all 19 pairs involving the signaling NaN. Examples: source `fmax(+0,-0)` returns +0; this glibc call returns -0. For `(1,sNaN)`, source returns 1 and host returns a quieted NaN, both raising the host FE_INVALID flag. For `(qNaN,sNaN)`, source returns the second signaling-NaN bit pattern without raising invalid in this build while host returns the first quiet NaN and raises invalid. The JSON preserves exact input/output bits, errno and flags. These are **observed implementation differences**, not findings that either implementation violates its own declared contract, and not Windows-versus-Darwin results.

Current Forge has `strcmp` but no catalogued `memcmp`, `fabs` or `fmax` service. Source inspection of `runtime/src/compat/crt/msvcrt.cpp::compare` shows Forge normalizes nonzero `strcmp` results to -1/+1; these musl/glibc executions return -25 for `strcmp("a","z")`. The source-inspected Forge value is not a newly executed Forge result. ISO C's sign contract alone cannot establish binary-observable equivalence to a particular Windows DLL's behavior. The measured differences mean a future forwarding qualification must name the original CRT version, input domain and FP state expectations; no adapter was accepted into production.

The Windows objects compiled with `-funwind-tables -ffunction-sections -fdata-sections -D_CRTBLD -D__LIBMSVCRT__`. They contain no undefined symbols for the four leaves. Windows execution, Darwin native forwarding, and Forge translation were not run. No execution timing was measured. These observations include this compiler's default FP assumptions; the probe does not qualify strict `FENV_ACCESS`, all rounding modes, or signaling-NaN behavior under other compiler flags. This experiment demonstrates source reuse at a narrow algorithm boundary and supplies concrete semantic counterexamples to unqualified library forwarding.

## Experiment 2: coherent termination-table component

The unchanged MinGW file implements `_initialize_onexit_table`, `_register_onexit_function`, and `_execute_onexit_table`. Its table contains three pointer fields, an allocation grows from 32 to 64 function-pointer slots, `_lock(8)` / `_unlock(8)` protect mutations, and execution detaches the active table before calling callbacks and freeing the detached allocation. The Windows object has exactly five undefined function references: `_lock`, `_unlock`, `calloc`, `realloc`, `free`.

For a **native Linux source-reuse feasibility probe**, a small compatibility `process.h` supplies the native forms of the declared table and function-pointer types; preprocessing redirects the three allocation calls to injectable host allocation wrappers. A pthread mutex supplies the lock mechanism. All pointers, state and callbacks in this harness are native host values. There is no attempt to pass a guest `_onexit_table_t` to the host build.

Nine scenario groups pass: null initialization/registration rejection; empty table execution; null callback storage/skipping; LIFO dispatch and repeat-execution no-op; 40-callback growth; initial allocation failure; growth allocation failure with prior entries preserved; callback registration during execution; independent tables. Final live allocation count is zero. During callback registration, the original detached batch produces trace 41; the callback added during that batch produces trace 3 on a second execution. The test deliberately records that snapshot behavior. It does not claim `_execute_onexit_table` equals Forge's legacy `_onexit`/`_cexit`, whose source processes a live guest callback stack.

The smallest reusable unit is the complete table operation family together with its allocator, lock and callback conventions. Replacing only registration, or sharing the table between native and guest implementations, would introduce mixed pointer representations or inconsistent cleanup authority. Source-level host reuse would need an opaque host-owned table with a guest-visible handle (only if the original ABI permits that), or explicit guest memory/callback adaptations; preserving the Windows build keeps the original table layout and delegates those problems to Forge's guest execution mechanisms. Guest `errno`/last-error behavior, failure policy and reentrant process termination still require qualification.

There are **zero edits to upstream implementation files** in either probe, but the native build is not a zero-adapter port. The compatibility header, allocator substitution macros, lock wrappers and harness are real downstream adaptation. The single-threaded harness does not qualify concurrent destruction, thread-detach behavior, throwing callbacks, longjmp, arbitrary callback type casts or Windows-specific failures. Source pointer traversal and casts retain their source compiler/ABI assumptions; these tests are not a proof that the source is portable under every optimizer.

## Experiment 3: reduced component-provider builds

The baseline is a deliberately selected component provider containing the four musl leaves plus the three MinGW onexit-table operations. It is **not a complete CRT**, and it is not the pinned Wine MSVCRT from the prior investigation. Both the baseline and reduced profiles are built from the start as DLLs without a module entry point. No application startup was removed or replaced. The leaf profile has no initialization obligations; the table profile requires explicit initialization and teardown by its owner and does not promise automatic process-exit or DLL-detach registration.

DLL exports are declared explicitly. The full component family links the toolchain's `libmsvcrt-os.a`, retaining Windows `msvcrt.dll` allocation and lock imports. All outputs use timestamp 0. `/lldmingw` is necessary for the proper MinGW COFF section associations: initial inspection caught a raw MSVC-mode `lld-link` invocation dropping generated unwind records. The final, verified reproducer uses the MinGW mode and retains both unwind entries for the two nonleaf table operations. This is why final structural inspection includes metadata instead of checking only successful linkage.

| Final build | File bytes | `.text` virtual bytes | Raw code bytes | Exports | Named imports | x64 unwind entries |
|---|---:|---:|---:|---:|---:|---:|
| `all`: seven exports, all sources, `/opt:ref` | 3,072 | 614 | 1,024 | 7 | 5 | 2 |
| `leaf_noref`: four leaf exports, all sources, `/opt:noref` | 4,096 | 614 | 1,024 | 4 | 5 | 2 |
| `leaf_gc`: four leaf exports, all sources, `/opt:ref` | 2,048 | 224 | 512 | 4 | 0 | 0 |
| `leaf_source`: only four source files compiled/linked | 2,048 | 224 | 512 | 4 | 0 | 0 |
| `leaf_data_root`: leaves plus exported `__imp__register_onexit_function` pointer, `/opt:ref` | 3,584 | 454 | 512 | 5 | 4 | 1 |

All five have entry RVA 0 and no TLS directory/callbacks. `all` and `leaf_noref` import exactly `_lock`, `_unlock`, `calloc`, `free`, `realloc` from `msvcrt.dll`; the exported-data-root control retains registration and four imports (`free` drops with the execution operation). The latter is a reachability-control artifact, not a recommended partial provider: it lacks the coherent teardown family. The static leaf archive also builds (2,680 bytes). Artifact file sizes include file alignment, export tables and metadata; `.text` sizes include alignment/thunks. No throughput or meaningful full-application footprint prediction follows from these tiny values.

This establishes three things with measurements: source component selection can avoid platform dependencies entirely for a stated leaf profile; reducing only exports does not necessarily remove dependency code/imports; a live exported pointer can keep both code and platform imports even when the corresponding function name is not exported. Removing the table operations is valid only for a profile that does not offer those operations or automatic termination behavior. It is not evidence that arbitrary CRT dependencies can be removed from existing applications.

The produced provider DLLs have no statically unresolved link symbols. Their remaining runtime requirements are the listed Windows imports, valid guest byte ranges for string/memory calls, a qualified FP environment, and (for the table family) allocation, locking, callback routing and explicit owner-managed lifecycle. They do not supply a process environment, streams, errno family, locale, arbitrary SEH or a full allocator.

Forge translation was **not executed**: the environment has no built Forge CLI or its development dependencies. The first independently verified architectural barrier is the current `compiler/src/lift/recovery.cpp::validateEntry` check, which rejects `module.dll` with `ENTRY_DLL` / “DLL lifting is unsupported”. This is a source-confirmed admission barrier, not a captured CLI result. Nothing in this experiment bypasses it. Single-image executables containing static source code would avoid that particular DLL gate but still require recovery, pointer semantics, instructions and runtime services to qualify; no such workaround was represented as successful provider integration.

## Reproduction

On Linux x86_64 with GCC, Python, Git, curl and tar:

```sh
mkdir -p build/tmp/rtp1
cd build/tmp/rtp1
mkdir -p rtp-inputs
git clone --depth 1 --branch v1.2.5 https://github.com/ifduyue/musl.git rtp-inputs/musl
git clone --depth 1 --branch v12.0.0 https://github.com/mingw-w64/mingw-w64.git rtp-inputs/mingw-w64
curl -fL https://github.com/mstorsjo/llvm-mingw/releases/download/20240619/llvm-mingw-20240619-ucrt-ubuntu-20.04-x86_64.tar.xz -o rtp-inputs/llvm-mingw.tar.xz
sha256sum rtp-inputs/llvm-mingw.tar.xz
tar -xf rtp-inputs/llvm-mingw.tar.xz -C rtp-inputs
python3 ../../../docs/research/runtime-provider-bootstrap/runtime_provider_probe.py \
  --musl rtp-inputs/musl \
  --mingw rtp-inputs/mingw-w64 \
  --toolchain rtp-inputs/llvm-mingw-20240619-ucrt-ubuntu-20.04-x86_64 \
  --output rtp-results
```

Check the archive digest against the table before executing downloaded tools. The script checks the two source commit IDs and clean working trees. Full commands and outputs are written to `commands.json` in the requested output directory; final `results.json`, native observation JSON and PE inspection text make the observations inspectable. GNU glibc math observations depend on that host implementation/version and are expected to differ on other hosts; they are recorded, not normalized into a cross-platform “pass”.

A second run in an independent output directory produced identical native observations, all five DLL metrics and all five SHA256 hashes. No Windows reference run, Darwin run, Forge build or production behavior test is claimed. The attempted initial apt install failed for lack of root/package-database access; the portable, explicitly fetched toolchain avoided requiring system changes.

## Licensing and maintenance implications of these particular probes

musl's [COPYRIGHT at the exact source revision](https://github.com/ifduyue/musl/blob/0784374d561435f7c787a555aeab8ede699ed298/COPYRIGHT) provides the applicable MIT-style grant and notices. The MinGW source file declares itself public domain and points to [DISCLAIMER.PD](https://github.com/mingw-w64/mingw-w64/blob/819a6ec2ea87c19814b287e21d65e0dc7f05abba/DISCLAIMER.PD); that file-level result must not be generalized to the whole project. The experiments did not download or redistribute Microsoft's `msvcrt.dll`; the open-source import archive describes an external dependency. A published provider artifact would need notices and a separate dependency/distribution assessment. No proprietary binary or generated PE should be committed with this investigation.

The ongoing maintenance burden for this narrow experiment is a pinned file inventory, a source-hash check, small build policy, ABI/import inspection and semantic regression coverage; no source fork was needed. A full CRT or stateful native adaptation could be much more expensive. The clean source component boundary, not the small measured import count by itself, is the useful architectural evidence.

## ABI and IR probe

[`abi-probe.c`](abi-probe.c) uses compiler builtin types and no platform headers.
[`abi_probe.py`](abi_probe.py) compiles the same source with Clang 18.1.8 for
Windows GNU, Windows MSVC and Darwin ARM64. It does not run any target code,
retarget a module or forward a guest pointer. [Recorded results](abi-results.json)
include the compiler banner, source/IR hashes, data layouts and flags.

From the repository root:

```sh
python3 docs/research/runtime-provider-bootstrap/abi_probe.py \
  --clang /absolute/path/llvm-mingw-20240619-ucrt-ubuntu-20.04-x86_64/bin/clang \
  --output /absolute/path/disposable-abi-output
```

| Compile target | `long` | `wchar_t` builtin | Pointer | `long double` | Record pointer offset | Record size | `va_list` size |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `x86_64-w64-windows-gnu` | 4 | 2 | 8 | 16 | 8 | 16 | 8 |
| `x86_64-pc-windows-msvc` | 4 | 2 | 8 | 8 | 8 | 16 | 8 |
| `arm64-apple-macosx11.0.0` | 8 | 4 | 8 | 8 | 16 | 24 | 8 |

All quantities are bytes. The record is `{ long number; wchar_t character;
void *address; }`, using `__WCHAR_TYPE__` for the target's builtin definition.
The Windows IR record is `{ i32, i16, ptr }`; Darwin is `{ i64, i32, ptr }`.
`read_number` already returns `i32` versus `i64`, and the frontend has emitted
different typed field accesses and alias metadata. Merely changing the module's
data-layout string cannot change those source type choices correctly.

The two Windows modules have the **same** data-layout string despite their
different `sizeof(long double)` constants. This directly demonstrates why the
LLVM layout string is not a complete source-ABI descriptor. All three
`va_list` sizes happen to equal eight, but their argument sources and lowering
are not thereby interchangeable: the Windows probe advances through eight-byte
slots and loads an `i32`; the Darwin probe emits `va_arg ... i64`.
[Apple's ABI contract](https://developer.apple.com/documentation/xcode/writing-arm64-code-for-apple-platforms)
and [Microsoft's x64 contract](https://learn.microsoft.com/en-us/cpp/build/x64-calling-convention)
remain the documentary references for actual calls.

All three compilations return zero. Replaying with the committed source-only
script reproduces the initial source and IR hashes. This tests frontend layout
differences with the pinned experimental compiler; it does not validate a new
IR instrumentation path, Windows SDK compatibility, MSVC implementation output,
or Forge's LLVM 23.1.5 optimizations.

## Current catalogue inventory

Run from the Forge checkout:

```sh
python3 -B docs/research/runtime-provider-bootstrap/audit_catalogue.py
```

The [recorded audit](catalogue-audit.json) pins the source file hashes and audited
tree. It counts 43 native function entries and 16 name matches against the 153
ordinary imports in the historical Wine inventory. Its `tree_head` will identify
the checkout used for a later repeat; matching source hashes, not a changed
documentation commit, establish identical input to this count. It does not
rebuild or execute Wine and does not qualify the matched services.
