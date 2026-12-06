# Stateful candidate: MinGW-w64 termination tables

Candidate **`mingw-onexit`**, supporting [RTP.1a](../runtime-component-sourcing-research.md).
The authoritative source/license closure is [provenance-stateful.json](provenance-stateful.json);
measured commands, results, artifact hashes and stage receipts are in
[stateful-evidence.json](stateful-evidence.json). Values summarized here are
interpretations of those records, not a separate inventory.

## Selection and recommendation

**Qualify this complete table-operation family next in RTP.2b, with a named
runtime/profile and instance owner. Defer production substitution.** It provides a
bounded example of reuse that owns allocation, growth, registration, detachment,
callback iteration and final release together. It does not provide normal process
exit, stream flushing, DLL lifecycle, thread-local destructor handling, or a CRT.
Forge would stop maintaining those table mechanics only after a qualified
integration demonstrated that the selected contract matches its consumer.

ReactOS was considered first. Its pinned
[`sdk/lib/crt/stdlib/atexit.c`](https://github.com/reactos/reactos/blob/22fb3bb2c1d8196cf501edbb49b3814739f7b016/sdk/lib/crt/stdlib/atexit.c)
labels itself as taken from Wine and implements `__dllonexit`: it appends one
callback by reallocating an externally owned table. That file supplies neither
complete table initialization nor the consumer's drain/lifecycle. Its short
origin comment does not establish the license of a usable closure. Selecting it
alone would leave Forge owning the missing coherent component. This is a
shortlist assessment of that file, not a claim that ReactOS has no broader exit
implementation or that a complete ReactOS/Wine closure is unusable.

The selected MinGW
[`onexit_table.c`](https://github.com/mingw-w64/mingw-w64/blob/819a6ec2ea87c19814b287e21d65e0dc7f05abba/mingw-w64-crt/misc/onexit_table.c)
implements `_initialize_onexit_table`, `_register_onexit_function` and
`_execute_onexit_table` in one unchanged 2,030-byte source file. Its three-field
ABI is declared in `corecrt_startup.h`. Original upstream MinGW is the acquisition
source; no ReactOS copy of this implementation is used. RTP.1 already established
host feasibility. This follow-up audits the actual incorporated headers/import
records, adds lifecycle probes, and examines an update rather than counting the
same initial smoke test as new evidence.

## Component boundary and versions

The caller owns an initialized `_onexit_table_t`. The component owns its allocated
callback buffer, using one allocator family and lock domain. Registration grows
capacity from 32 entries by doubling. Execution captures the existing buffer,
resets the caller's table under lock, releases the lock, invokes the captured
callbacks in reverse order, then frees that buffer. A callback can therefore
create a new buffer while the old one remains live. Detachment is an ownership
transfer to the active drain; a callback-created batch belongs to the caller's
new table state. Null callback entries are skipped by this implementation.

The dependency set is `_lock`, `_unlock`, `calloc`, `realloc`, and `free`.
The lock index is the source constant `8`; that number is a selected CRT's lock
contract, not a portable mutex identifier. No FILE, locale, floating-point, TEB,
PEB, manifest, API-set, static TLS or direct host-TLS dependency occurs in this
selected C translation unit. Allocator failure and the implementation of the
external lock/allocator still have their own errno, last-error, TLS and lifecycle
semantics. The host shim does not establish those Windows effects.

[Microsoft documents these names](https://learn.microsoft.com/en-us/cpp/c-runtime-library/execute-onexit-table-initialize-onexit-table-register-onexit-function?view=msvc-170)
as internal CRT infrastructure. It treats the table layout as opaque and requires
initialization before use and reinitialization after execution. **A 24-byte table
in the selected MinGW Win64 headers is not a promise about every Microsoft CRT.**
The three function names and similar pointer fields cannot establish a shared
ABI with legacy MSVCRT, every UCRT build, or any particular Windows release.

Consequently, repeat execution and callback-created registration in these probes
characterize MinGW's selected implementation. They do not extend Microsoft's
published preconditions. A reference fixture must distinguish documented valid
usage from observations of one implementation's internal behavior. Selecting a
compatibility profile must state which evidence it needs.

The currently source-inspected Forge
[`termination.cpp`](../../../runtime/src/compat/crt/termination.cpp) processes a
**live** callback registry; entries added during cleanup are consumed in that
cleanup. The selected MinGW operation processes a **detached snapshot**. Reusing
the table's storage mechanics does not justify changing Forge's working legacy
`_onexit`/`_cexit` behavior. These are different guest requirements until a
qualified boundary explicitly relates them.

## Actual source and build closure

| Build | Incorporated closure and remaining dependencies |
| --- | --- |
| Linux provider object | Unchanged MinGW source plus two original declaration shims, with `-nostdinc`. The provider object's only undefined symbols are the two lock functions and the three redirected allocator functions. It incorporates no glibc headers. |
| Linux host harness | Reuses RTP.1's original declaration/baseline harness and adds [stateful-lifecycle.c](stateful-lifecycle.c). All buffers, callback addresses and table pointers are host-owned. glibc/pthread and GCC test/sanitizer support remain test infrastructure. No host executable is distributed. |
| Windows x64 object | Unchanged MinGW source plus 16 MinGW headers and three LLVM headers, captured by the actual preprocessor. This uses implementation revision v12 and the toolchain's separately pinned header revision, **not** v12 headers by assumption. |
| Windows table-only DLL | That object plus five retained COFF short-import members from the packaged `libmsvcrt-os.a`. These describe an external `msvcrt.dll`; they are not its implementation. No application startup or Microsoft DLL is copied. |

The preprocessor manifest identifies every actual header by hash. The toolchain's
MinGW header revision is `7c9cfe6708cafc83c14a2654308b2db62b126eae`.
The installed headers were compared with that source: ordinary copies match,
`_mingw.h` matches the recorded CRT/Windows-default substitutions, and
`sdks/_mingw_ddk.h` matches its template with DDK availability set to `1`.
Those are configuration facts, not compatibility claims about the requested
Windows default. The three LLVM headers have their own license notices.

No assembly or generated numeric tables are used. The generated import archive's
source descriptors are `msvcrt.def.in`, `func.def.in`, and `crt-aliases.def.in`.
Their source hashes, the archive-composition/build recipes, the packaged archive
hash and all five retained import-member hashes are recorded. The archive was
not rebuilt from the producer's complete build transcript, so an exact
source-to-packaged-archive reproduction remains an explicitly recorded gap.
The selected link adds no other CRT implementation object from that archive.
The three `__imp__...` pointer definitions emitted by the source are removed by
link GC because this DLL profile exports only the three functions. They are
MinGW link conveniences, not additional claimed guest data exports.

The DLL is purpose-built with entry RVA zero and no TLS. Its owner must initialize
and drain its tables explicitly. This is not a modified application's startup;
no original application is executed or bypassed by the probe.

## Licensing assessment for this closure

**Confirmed source text:** the implementation and most included MinGW headers
expressly declare public-domain placement and refer to `DISCLAIMER.PD`. Two
included MinGW headers lack an individual notice: `_mingw_off_t.h` and the
`_mingw_ddk.h.in` template. The repository's `COPYING` supplies a ZPL-2.1 default
for material not prominently marked otherwise. The import-descriptor templates
also have no alternative notice. Three compiler headers expressly identify
Apache-2.0 with the LLVM exception. This is a mixed closure; the source file's
public-domain notice is not an artifact-wide license determination.

**Engineering route:** retain the applicable public-domain disclaimer, MinGW
copyright/ZPL conditions, and LLVM notices with a distributed source or binary
artifact. For ZPL-covered modifications retain prominent change/date notices;
its source/binary notice, non-endorsement and trademark conditions still apply.
No source-file edits were required for these experiments, but the two native
headers, allocator redirections, lock adapter and export/build recipe are real
Forge-owned adaptation. Build-only compiler licensing does not relicense
arbitrary program output; included headers and generated import records require
the separate output-provenance assessment recorded here.

| Integration form | Component-specific assessment and limit |
| --- | --- |
| Source in Forge's native runtime | A potentially compatible sourcing route under the examined notices; needs guest-aware table, callback and allocator adaptation. Preserve Forge's license and upstream notices. Native integration is not currently qualified. |
| Separate open-source provider library | Retain the closure's notices and identify the allocator/lock implementation and its license. Building this DLL did not supply that implementation. |
| Translate a guest PE and incorporate output | The same source/license provenance remains relevant after translation. This closure has no identified LGPL relinking condition, but all linked providers/application code require separate review. Current DLL admission blocks execution. |
| Local user-supplied provider | Representation and technical admission are separate from provenance/distribution policy. The selected artifact can be identified by hash even without an official compatibility label; it cannot execute through a missing loader/callback facility. |
| Distribute a completed port | Inventory the real included allocator, locks, host bridges, application and other runtime code, and preserve their own conditions. The five external import descriptions do not license or supply a proprietary dependency. No completed distribution is approved by this experiment. |

**Policy recommendation:** keep this component on the open-source qualification
path. Use an open-source, qualified dependency implementation for a supported
distribution; do not mistake an import-library-only link for a self-contained
open-source runtime. Public-domain dedication recognition, copyrightability of
small declarations/stubs, and the obligations of a particular combined output
remain legal questions. This is not legal certification.

## Probe B: measured behavior and ownership

[The reproducer](stateful_probe.py) compiles each pinned revision at `-O2` and
executes two Linux harnesses. The existing nine RTP.1 groups cover initialization,
empty/null entries, LIFO behavior, growth, initial/growth allocation failure,
registration during execution and independent tables. Five added groups cover:

| Scenario | Observed trace / owner result |
| --- | --- |
| Callback recursively drains the already detached table | `41`; inner empty drain does not consume the outer buffer. |
| Callback registers a new batch and drains it recursively | `431`; two allocated buffers coexist, then each is freed once. |
| Callback's new-batch allocation fails | `41`; original detached callbacks still complete, failed registration leaves no new allocation. |
| Callback registers into a different initialized table | First drain `51`, second drain extends to `513`; independent table state remains live until its own drain. Both tables use the same test allocator and lock; this does not qualify separate CRT heaps. |
| Reinitialize explicitly before later reuse | Both normal cycles complete with zero live allocations and no held lock. |

The same observations hold for v12 and v13 in this host/compiler configuration.
Allocation-failure injection is a host wrapper returning null; it does not model
Windows errno or failure-injection behavior. No concurrent threads, malformed
raw table contents, throwing callbacks, nonlocal exit or process/DLL teardown are
exercised. A second clean disposable output directory reproduced host observations
and the DLL digest. The 14 scenario groups are behavioral observations of selected
source, not 14 Windows compatibility passes.

GCC ASan/UBSan instrumented and exercised the original provider C object and both
host harnesses. The first leak-enabled run failed with a LeakSanitizer fatal
error and a diagnostic mentioning unsupported ptrace. The failed receipt is
retained. Separate runs with explicit `ASAN_OPTIONS=detect_leaks=0` passed ASan
and UBSan; these are not LSan passes and do not prove the cause of the first
failure. The harness's allocation counters independently end at zero for its
owned buffers. glibc internals and any guest/Darwin execution were not instrumented.

There are source-level qualification concerns even with passing harnesses:

- The reverse loop forms a one-before-begin pointer before its final comparison;
  ISO C pointer arithmetic does not make that a portable proof-safe idiom.
- Registration accepts an integer-return callback type but stores/calls through a
  void-return type. An ABI may tolerate the ignored result; this does not establish
  source-language compatibility for every compiler/optimization mode.
- Growth has no explicit size-overflow guard. A future native bridge must validate
  admitted table state, sizes, resource limits and allocation domains before
  enabling untrusted access. `_execute_onexit_table(NULL)` is not exercised or
  endorsed; it dereferences its input. Initializing over a live buffer would lose
  that buffer's owner, so lifecycle preconditions matter.

GCC ASan/UBSan passing these finite cases is not proof that those assumptions are
safe. A production native adaptation must resolve them with a narrowly reviewed
patch or a justified target-specific contract; changing the loop is not part of
this research PR. Preserving the PE instead subjects its actual machine behavior
to Forge's own memory/execution admission, which is not yet available for it.

## Build result and execution limits

The table-only PE has three function exports, five imports, two x64 unwind
entries, no TLS and no automatic entry. Its measured size is 2,560 bytes with
390 virtual `.text` bytes. The source and resulting PE hashes match between
v12 and v13 when built with the same pinned toolchain/configuration. These tiny
artifact sizes are not full-CRT size or maintenance-saving estimates.

Source inspection, host compilation/execution, Windows cross-compilation and PE
inspection passed. **Windows reference execution, pinned Wine execution and
Darwin ARM64 execution were not run.** A Forge CLI is not built here; independently,
current `recovery.cpp::validateEntry` rejects DLL lifting with `ENTRY_DLL`.
That is a source-confirmed capability blocker, not an observed CLI rejection of
this DLL. The experiment cannot nominate an unsupported instruction as the first
execution failure because execution never reached instruction lowering.

A native source route would need explicit guest-memory access and callback
translation, exact table/data identity and one lifecycle/allocator owner. No
upstream pointer may be treated as a native pointer to a guest VA. Native adapter
code is trusted host code and is not sandboxed by checked accesses elsewhere.
A guest route needs DLL/multi-image identity, dependency binding and admitted
callbacks in addition to memory and lifecycle support. Lock semantics remain
bounded by the present managed-execution restriction; the source's lock calls do
not qualify contended execution or permit lifting CONC restrictions.

## Update cost: bounded v12 to v13 comparison

The second pin is MinGW v13, `de62c283f3383bd825c98518cb0a42ba071d4ac2`.
`onexit_table.c`, `process.h`, `COPYING` and `DISCLAIMER.PD` are byte-identical
between the two source pins. `corecrt_startup.h` gained initialization,
argument/environment and app-type declarations while retaining the examined table
fields and signatures. The source-only probe therefore needs no update patch,
and its two source versions produce identical measured DLLs against the **same**
20240619 toolchain. This is not a rebuild with v13's entire headers/runtime.

The adjacent `crtdll.c` consumer did change materially: table initialization moved
into its attach sequence with return handling, and startup/detach logic changed.
The corresponding source hashes are retained. That consumer is not incorporated
in this probe. Taking a broader bootstrap component later requires re-auditing
its lifecycle rather than treating identical table code as an unchanged CRT.
This is concrete evidence for pinning implementation, headers, build configuration
and surrounding lifecycle separately; it does not measure long-term update cost.

## Reproduction

Use the verified LLVM-mingw 20240619 UCRT Linux x86_64 toolchain from
[RTP.1's acquisition recipe](../runtime-provider-bootstrap/experiments.md#reproduction).
Use clean pinned MinGW source checkouts, GCC, Python 3, binutils `nm`, and a Linux
host with pthreads. The script checks v12/v13 commit IDs and clean source status,
accepts an empty output directory, performs no downloads and never executes PEs.

```sh
git clone --depth 1 --branch v12.0.0 https://github.com/mingw-w64/mingw-w64.git build/tmp/rtp1a/mingw-v12
git clone --depth 1 --branch v13.0.0 https://github.com/mingw-w64/mingw-w64.git build/tmp/rtp1a/mingw-v13
python3 docs/research/runtime-component-sourcing/stateful_probe.py \
  --mingw build/tmp/rtp1a/mingw-v12 \
  --update-mingw build/tmp/rtp1a/mingw-v13 \
  --toolchain /absolute/path/llvm-mingw-20240619-ucrt-ubuntu-20.04-x86_64 \
  --output build/tmp/rtp1a/stateful-output
```

On a host where LSan cannot run, `--asan-disable-leak-detection` selects the
explicitly narrower mode used for the successful recorded sanitizer runs.
Keep the original failed receipt if diagnosing such a failure; a successful retry
alone does not establish its cause. Exact producer commands and environment
overrides are in the checked-in evidence. Re-run with a second empty output
path to compare semantic results and PE hashes; absolute command/dependency paths
will differ.
