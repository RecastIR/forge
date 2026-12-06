# Selected table contract and independent references

This supports [RTP.2b](../runtime-stateful-qualification.md). The selected required
interface is the **Windows x64 application-mode UCRT onexit-table family**, not
legacy MSVCRT process cleanup. Concrete runtime versions and observed module
identity belong in each backend's receipt. Source/build provenance for the MinGW
candidate remains authoritative in
[RTP.1a's inventory](../runtime-component-sourcing/provenance-stateful.json).

## Contract selection

[Microsoft's table documentation](https://learn.microsoft.com/en-us/cpp/c-runtime-library/execute-onexit-table-initialize-onexit-table-register-onexit-function?view=msvc-170)
identifies three internal CRT operations. Initialization must precede registration
or execution. Registration appends a function. Execution invokes the table's
functions, clears the table and returns; another use requires reinitialization.
Success is zero and failure is negative. The table is explicitly opaque to
external code. That page does not specify allocation policy, errno, locking,
recursion, exception handling or callback-created registrations. Direct
application use is discouraged; this investigation examines an infrastructure
consumer. These limits define the primary corpus, rather than silently extending
its guarantees with behavior observed in one implementation.

| Runtime identity | Relationship to the selected contract | Evidence boundary |
| --- | --- | --- |
| System `msvcrt.dll` | Existing Forge `_onexit`, `atexit`, `_cexit`, `exit` profile stays separate. | The new receipt inventories actual installed exports; historical legacy cleanup references remain historical legacy evidence. |
| `msvcr80/90/100/110/120.dll` | Versioned CRT implementations are distinct occurrences and profiles. | Presence/exports are observed only for installed System32 artifacts. Missing files do not prove exports are absent from every installation or app-local version. |
| `ucrtbase.dll` | Direct requested provider for the selected application-mode table operations. | Runtime file, version, export record and actual address-owning module are recorded independently of producer headers. |
| `api-ms-win-crt-runtime-l1-1-0.dll` | Alternate requested API-set route to the same named contract. | Requested name, loaded module and actual function owners are retained separately. Loader routing is measured, not inferred from an import library. |
| MinGW's fallback component | Candidate algorithm supplying the same three names where older CRT import libraries need compatibility extras. | Its imports of allocation/locking from MSVCRT do not turn this into legacy `_onexit` or process termination. |

The [UCRT migration documentation](https://learn.microsoft.com/en-us/cpp/porting/upgrade-your-code-to-the-universal-crt?view=msvc-170)
explains the split introduced in Visual Studio 2015 between UCRT functionality
and compiler-specific vcruntime, with headers and libraries supplied by the
Windows SDK. Therefore a producer compiler version, a header version and a
loaded runtime version are independent evidence fields. Its deployment discussion
also distinguishes the UCRT implementation from API-set forwarding DLLs. This
investigation copies neither Microsoft runtime binaries nor SDK implementation
source into the repository, and grants no provider distribution approval.

MinGW v12's
[`Makefile.am`](https://github.com/mingw-w64/mingw-w64/blob/819a6ec2ea87c19814b287e21d65e0dc7f05abba/mingw-w64-crt/Makefile.am)
places `misc/onexit_table.c` in `src_msvcrt_common`, described there as source for
all `libmsvcr*.a` compatibility additions. It is not in `src_ucrtbase`.
The same revision's
[`ucrtbase.def.in`](https://github.com/mingw-w64/mingw-w64/blob/819a6ec2ea87c19814b287e21d65e0dc7f05abba/mingw-w64-crt/lib-common/ucrtbase.def.in)
and
[API-set export description](https://github.com/mingw-w64/mingw-w64/blob/819a6ec2ea87c19814b287e21d65e0dc7f05abba/mingw-w64-crt/lib-common/api-ms-win-crt-runtime-l1-1-0.def.in)
name all three functions. These are upstream link/build declarations, not an
independent Microsoft execution oracle.

## ABI and storage

The selected source signatures are `int __cdecl (_onexit_table_t *)` for initialize
and execute, and `int __cdecl (_onexit_table_t *, _onexit_t)` for registration.
`_onexit_t` is `int (__cdecl *)(void)`. Under the selected Windows x64 ABI, pointer
arguments occupy the ordinary integer argument locations and the API returns
an `int`; callbacks take no arguments and return an integer which this fixture
does not use. Microsoft also documents LIFO ordering for the distinct public
[`_onexit` API](https://learn.microsoft.com/en-us/cpp/c-runtime-library/reference/onexit-onexit-m?view=msvc-170).
The reference records table ordering directly; it does not use that separate API
as a substitute for table execution evidence.

The original MinGW
[`corecrt_startup.h`](https://github.com/mingw-w64/mingw-w64/blob/819a6ec2ea87c19814b287e21d65e0dc7f05abba/mingw-w64-headers/crt/corecrt_startup.h)
declares three `_PVFV *` fields. The Windows fixture instead compiles its table
storage using the actual installed Microsoft SDK type and records its size and
alignment. Its Wine build uses the pinned MinGW SDK type and records that header's
hash. Both initialize zero-initialized host-owned storage through the APIs;
neither reads, writes, copies, compares or serializes the table fields.
Equal sizes or similar declarations are insufficient evidence that arbitrary
runtime instances can share their table buffers or encoded contents.

The original MinGW
[`crtdll.c` consumer](https://github.com/mingw-w64/mingw-w64/blob/819a6ec2ea87c19814b287e21d65e0dc7f05abba/mingw-w64-crt/crt/crtdll.c)
provides a bounded example: a static table has storage in the image, while its
initialization, registration and execution occur through this family. It does
not access this table's individual fields. This observation does **not** prove
that every original Microsoft startup object, other runtime, or application
has an equally closed access pattern.

For Forge, the guest storage address is still an observable object identity,
with an allocation extent, alignment and access permissions. A private native
representation could be compatible only within an explicitly qualified,
API-only consumer boundary which preserves that identity and all access/fault
semantics. A bridge must have one authoritative representation, a lifetime tied
to the runtime occurrence and guest allocation incarnation, and no independently
mutable mirror. If any admitted original code directly accesses table storage,
its guest representation remains authoritative. This research does not add a
registry or establish that a private representation already has such a bridge.

## Lock identity is implementation-specific

The selected
[MinGW source](https://github.com/mingw-w64/mingw-w64/blob/819a6ec2ea87c19814b287e21d65e0dc7f05abba/mingw-w64-crt/misc/onexit_table.c)
names its local constant `_EXIT_LOCK1` and gives it the value **8**. Registration
and detachment acquire that external `_lock` and release it before callbacks;
allocation/growth happen while it is held. Initializing a table does not acquire
it. Thus ordinary callback reentry does not require the table routine itself
to retain a recursive lock across the call. It does require the lock's external
owner, recursion behavior, allocator interaction and failure policy to be known.

Pinned Wine 8 makes the identity hazard concrete. Its
[`mtdll.h`](https://github.com/wine-mirror/wine/blob/6677c044abb711f423fadfb61f2c9a37da6ff686/dlls/msvcrt/mtdll.h)
assigns **8 to `_CONIO_LOCK` and 13 to `_EXIT_LOCK1`**. Its
[`lock.c`](https://github.com/wine-mirror/wine/blob/6677c044abb711f423fadfb61f2c9a37da6ff686/dlls/msvcrt/lock.c)
has a static lock table and uses lazily initialized critical sections. Its table
operations in
[`exit.c`](https://github.com/wine-mirror/wine/blob/6677c044abb711f423fadfb61f2c9a37da6ff686/dlls/msvcrt/exit.c)
use a separate static `MSVCRT_onexit_cs`; the public table exports are included
for `_MSVCR_VER >= 140`. These facts do not establish the internal lock identity
of the measured Microsoft UCRT.

Windows critical sections permit recursive acquisition by their owning thread
and require one matching leave per acquisition; see
[the platform contract](https://learn.microsoft.com/en-us/windows/win32/api/synchapi/nf-synchapi-entercriticalsection).
This supports the interpretation of Wine's source, not universal equivalence
between every `_lock(8)` and a Win32 critical section. Forge must qualify a
lock key within its selected CRT occurrence/dependency domain. A process-global
host mutex or a lock inferred only from the number 8 would merge unrelated state
and could impose a lock-order relationship that the actual provider never had.

## Executed corpus and interpretation

[The fixture](reference-fixture.c) uses child-process isolation and bounded event
counts. [The runner](reference.py) builds baseline and optimized fixtures,
records producer and SDK identities, and writes machine-readable observations.
Each backend runs both direct-UCRT and API-set request routes. Every callback is
a typed host/Windows function belonging to the fixture; no guest callback VA
is converted into a native function pointer.

| Corpus | Cases | Meaning |
| --- | --- | --- |
| Primary | Empty, single, three-callback order, duplicate callback, 130 registrations, independent tables, legitimate same-table sharing, explicit reinitialization after completion. | Obeys documented initialize/use/reinitialize sequence. Observes successful returns, callback trace and API effects. Growth is exercised behaviorally; private capacity is not inspected. |
| Characterization | Registration during callback, cross-table registration, nested same table, nested registration/execution, nested other table. | Captures implementation-specific reentry. A second execute without reinitialization is used only in the explicitly labeled registration-during case to observe retained callback-created active registrations. No such behavior becomes a public precondition guarantee. |
| Terminal characterization | A callback records its marker then invokes Windows `ExitProcess(37)`. | Captures an actual process-terminal Windows/Wine outcome. It cannot prove that detached native resources were released, or that Forge can safely propagate termination through native callback frames. |

For each operation the fixture seeds the selected runtime's `_errno` value and
Windows last-error value, then records both immediately after the call. Callback
logging and nested operations are part of this instrumented experiment and can
affect these values; they are not an error-state promise of the API. This does
not inject allocation failures into Microsoft UCRT or establish its exact errno
behavior on failure.

Each child records the actual address-owning module using
`GetModuleHandleExW(FROM_ADDRESS)` after `GetProcAddress`. The runner verifies
that file's hash and its export records, including recorded forwarders, and
retains version data. It also records SDK header hashes and compiler flags.
Header identity never supplies runtime identity. The `/MT` Windows fixture owns
its ordinary logging/runtime support separately from the dynamically resolved
UCRT functions under examination. Wine uses the repository's pinned image and
existing capture supervisor; its observations remain independent of Windows.

The machine-readable records retain operation ordering and phase boundaries,
which matter even when two implementations eventually produce the same callback
set. Optimized/baseline equality is a reference-stability check, not a proof of
candidate equivalence. Completion of a child, compilation or ordinary CI does
not qualify a Forge provider. Allocation domains, guest memory, callbacks,
retirement, terminal effects and original consumer roots remain separate gates.

## Receipt storage and exact comparison

Repeated observation sequences are stored once in the checked-in reference
receipts. [The record helper](reference-record.py) verifies SHA-256 references
for each sequence, each child event stream, the full original JSON value and,
for the producer's normal JSON formatting, the original receipt file bytes.
No operation, phase, callback, result, child identity, compiler flag or capture
location is removed. Original raw receipts remain in the cited hosted artifacts;
compaction records their input-file digest. Where the newer producer recorded raw
stdout lengths and hashes, those fields are preserved. Earlier receipts contain
parsed event hashes only; compaction does not invent missing raw-byte evidence.

Reconstruct and verify a reference in a fresh disposable output directory:

```sh
python3 docs/research/runtime-stateful-qualification/reference-record.py \
  verify docs/research/runtime-stateful-qualification/wine-reference.json
python3 docs/research/runtime-stateful-qualification/reference-record.py \
  hydrate docs/research/runtime-stateful-qualification/wine-reference.json \
  --output build/tmp/rtp2b-reference-replay/wine-reference-raw.json
```

The final reference runner records an isolated characterization's abnormal exit
and exact process status, then continues with a new child for the next case.
Missing startup/module identity, failed primary cases, or a zero-exit child with
no completion still fail capture. Baseline/optimized comparisons continue to
require identical process statuses and complete semantic event sequences. A
recorded access violation is an observation of a particular runtime and case,
not successful conformance or permission to execute that boundary in Forge.

[The comparator](compare-references.py) refuses incomplete reference corpora and
verifies the source experiment's original/adapted baseline/optimized receipts
before comparing them. Windows/Wine comparisons retain API errno and last-error
observations, stderr, process status, event order and completion. Comparing either
reference to the native source harness removes only `errno` and `last_error`
from semantic result events; that harness does not model the Windows error
state. Original callback order, phases, operation return values and completion
remain intact. Actual process termination has no equivalent source-harness case
in this corpus and is listed as an explicit exclusion.

```sh
python3 docs/research/runtime-stateful-qualification/compare-references.py \
  --windows docs/research/runtime-stateful-qualification/windows-reference.json \
  --wine docs/research/runtime-stateful-qualification/wine-reference.json \
  --native docs/research/runtime-stateful-qualification/native-reference-results.json \
  --output build/tmp/rtp2b-reference-replay/reference-comparison.json
```

Comparison receipts distinguish repeated child comparisons from distinct named
cases, preserve exact mismatch details, and identify both inputs by digest.
Differences are reported without changing expected observations. Agreement on
ordinary initialized-table usage cannot erase a difference in callback reentry,
terminal behavior, failure ownership or implementation-specific table contents.

## Final measured reference results

The complete capture used source commit
`8a91898f8aa9d21b978fc384895e096d82fcf1af` in
[run 47597969371](https://github.com/RecastIR/forge/actions/runs/47597969371):
[Windows job](https://github.com/RecastIR/forge/actions/runs/47597969371/job/145919323827)
and [Wine job](https://github.com/RecastIR/forge/actions/runs/47597969371/job/145919323502).
The self-contained [Windows receipt](windows-reference.json),
[Wine receipt](wine-reference.json), and
[computed comparison](reference-comparison.json) retain the full evidence.

| Identity | Windows observation | Wine observation |
| --- | --- | --- |
| Environment | Windows Server 2022 Datacenter, build `20348.5870`, runner image `20261129.381.1`. | Wine `8.0~repack-4`, Debian pinned package environment from the existing reference Dockerfile. |
| Actually resolved implementation | System32 `ucrtbase.dll`, version `6.2.20348.5756`, 1,149,616 bytes. | Wine System32 `ucrtbase.dll`, reported file version `10.0.14393.2247`, 4,109,373 bytes. This file version does not make it a Microsoft runtime. |
| Runtime SHA-256 | `d06d0a421398fb663c6c49586e09774143460fdb1dce489aa9844846b9398555` | `bc4fa8aa2bdc0d970355e410c418b4122cc878d231cab379f7bce6da1657e585` |
| Producer | MSVC `19.44.35230`, x64, `/MT /Od` and `/MT /O2`; Windows SDK/UCRT headers `10.0.26100.0`. | GCC `12-win32`, Debian package `12.2.0-14+25.2`, `-static -O0` and `-static -O2`; MinGW headers `10.0.0-3`. |
| Caller-owned table storage | SDK-defined size 24 bytes, alignment 8. | MinGW-defined size 24 bytes, alignment 8. |

Both request routes resolved the three selected functions and `_errno` to their
respective `ucrtbase.dll`, with the following direct export identities. No
forwarder was present in these four entries of the actual owning modules.

| Function | Windows ordinal / RVA | Wine ordinal / RVA |
| --- | --- | --- |
| `_initialize_onexit_table` | 375 / `0x22c30` | 377 / `0x252e0` |
| `_register_onexit_function` | 1755 / `0xf070` | 1757 / `0x25360` |
| `_execute_onexit_table` | 237 / `0x1bc50` | 239 / `0x253c0` |
| `_errno` | 231 / `0x18670` | 233 / `0x20490` |

On this Windows installation, the separately loaded System32 `msvcrt.dll` and
`msvcr120.dll` exported `_errno` but none of the three table APIs. The other
examined versioned CRT files were absent from System32. The pinned Wine artifact
inventory likewise contained no selected table exports in its examined legacy
or versioned CRT DLLs. These observations are artifact-specific; they do not
claim that every Windows installation or app-local runtime has that inventory.

### Comparison counts

Each named case ran four times per backend: two optimizations multiplied by two
request routes. All 28 baseline/optimized comparisons agreed within each backend,
including exact fault statuses and incomplete traces for the faulting Windows
characterizations. The native source comparison verified all 52 measured runs
across original/adapted source and baseline/optimized builds, plus a clean replay.

| Comparison | Primary cases | Characterization cases |
| --- | --- | --- |
| Windows versus Wine | 32 of 32 child comparisons match, representing all eight named primary cases. | 12 of 24 match; the 12 differences represent three named cases, each repeated four times. Eight differences include exit status and completion. |
| Windows versus original/adapted native MinGW source | 32 of 32 match after the declared error-field projection. | Eight of 20 returning-case comparisons match; twelve differ in the same three named cases. Actual terminal execution is excluded from this source comparison. |
| Wine versus original/adapted native MinGW source | 32 of 32 match after the declared error-field projection. | All 20 returning-case comparisons match. Actual terminal execution is excluded. |

There were **no observed errno or last-error differences** between Windows and
Wine. Every recorded operation result retained the seeded pair `123` and
`0x5a17`; operations interrupted by a process fault or terminal callback have no
return observation. This is a finite success/reentry experiment with callback
logging. It neither specifies API error state nor qualifies allocation-failure
errno behavior.

### Reentry and terminal traces

The following traces preserve the observation boundary where it matters.
Numbers are stable fixture event identifiers; `7`, `9` and `11` mark continuation
inside a callback after its nested call, rather than separately registered
callbacks. `phase` is emitted after the first outer execution returned. The
JSON's `callback_count` counts these emitted events. It retains every
registration, API return and nested-execution boundary as well. The
[callback map](callback-contract.md) identifies each actual function and effect.

| Named case | Windows UCRT | Wine / native MinGW source |
| --- | --- | --- |
| Registration during execution | `4, 3, 1, phase`; callback 3 is consumed during the first execution. | `4, 1, phase, 3`; the newly registered callback is retained for the later execution. |
| Nested execution of the same table | `6, 1, 7`, then process status `3221225477` (`0xC0000005`); outer execution does not return and there is no completion marker. | `6, 7, 1, phase`, normal completion; inner empty execution does not consume the detached outer batch. |
| Register then recursively execute the same table | `8, 3, 1, 9`, then status `3221225477` (`0xC0000005`), without outer completion. | `8, 3, 9, 1, phase`, normal completion; nested and outer detached batches remain separate. |
| Register into another table | Both references and native source observe `5, 1`, the after-A phase, then `3, 2`, with normal completion. | Same. |
| Execute another table from a callback | Both references and native source observe `10, 2, 11, 1`, then the after-A phase, with normal completion. | Same. |
| Callback invokes `ExitProcess(37)` | Callback `12`, process status 37, no returning execute result or completion marker. | Wine observes the same actual terminal outcome. The native source comparison does not run this case. |

The two faulting same-table cases are deliberately **implementation
characterization outside the documented primary lifecycle guarantees**. These
observations do not diagnose the internal cause of the access violation, require
Forge to reproduce a host crash, or establish unsafe reentry as an unconditional
Windows compatibility promise. They do establish that a successful MinGW/Wine
reentry test cannot stand in for observed behavior of this Microsoft UCRT.

The evidence supports a bounded ordinary-usage match and rejects an assumption
of broad reentry equivalence. It remains insufficient for production adoption:
no guest-memory bridge, cross-image callback, allocation-failure oracle, native
terminal-frame cleanup, exception propagation, concurrent guest execution or
provider retirement has been qualified by these reference calls.

### Retained attempts and artifact integrity

[Windows attempt 1](windows-attempt-1.json) failed fixture compilation under
`/W4 /WX` because a constant pointer-size condition triggered C4127. It executed
no source cases. Replacing that compile-time condition with C11 static assertions
preserved the check without suppressing the warning.
[Windows attempt 2](windows-attempt-2.json) recorded eleven children before the
original supervisor stopped at the first abnormal characterization. Its partial
observations remain available and are not relabeled as complete. The final
supervisor preserves such isolated process outcomes and continues with fresh
children, while keeping the primary and optimization assertions intact.
The bounded verifier confirms that all eleven overlapping children from the two
independent jobs have identical identity and semantic events, exit statuses and
stderr, with identical fixture source, compiler/header/build inputs, O0/O2
executable hashes and resolved runtime artifact identities.
This is a partial eleven-child replay, including the first abnormal result;
it is separate from the final capture's optimization comparisons and does not
establish a second complete 56-child Windows replay.

A later clean-job capture at source `f48315c33ba0a0eb7814673743b9250df59ffc67`
does supply a complete independent replay: the retained
[Windows replay](windows-reference-replay.json) and
[Wine replay](wine-reference-replay.json), produced by
[run 47599468026](https://github.com/RecastIR/forge/actions/runs/47599468026),
each match all 56 original child records exactly, including raw stdout hashes,
identity and semantic events, process faults, completion/outcome and stderr.
Both backends retain identical fixture source, compiler/header/build metadata,
O0/O2 executable hashes and resolved runtime artifacts; the earlier primary
receipts remain unchanged, and this full replay is distinct from the partial
eleven-child comparison and each capture's baseline/optimized comparisons.

The Windows environment is unchanged. The Wine replay used host kernel
`7.0.0-1020-azure` instead of `7.0.0-1018-aws` and a rebuilt Docker image ID
`sha256:1ec3fb10089774b92d9cac4c5919bc297b927b1f4f207beca3b936ee62d360d9`
instead of `sha256:2b2144db678e2bec9fe7a1bfc5de8c874d7b8b2977109726159e6817a08e600f`;
the Wine/package versions and measured compiler, executable and runtime bytes
remain identical. The verifier records those environment differences separately
instead of claiming an identical host or Docker image.

Final raw receipt SHA-256 values, reproduced byte-for-byte by hydration, are:

- Windows: `31af8d2d307576175e9ab01867a04d667165341ad62a7e8c87e8dd980b704e94`.
- Wine: `31834fb1d58a4b6bd906944721c9c8a1b3c288d37de3b9f14dafb166909536c5`.

Capture URLs added during compaction live in the encoding wrapper rather than
modifying the original receipt. No generated PE, SDK header, proprietary runtime
or downloaded provider artifact is included with these textual results.

### Exact producer byte forms and offline record verification

The final Windows and Wine input hashes differ because the Windows producer
files contain CRLF line endings. The Windows hashes match the exact pinned Git
blobs after LF-to-CRLF re-encoding; the Wine/native hashes match the original LF
bytes. The verifier proves those two byte forms explicitly. It does not replace
the recorded hashes with normalized values or infer that arbitrary source edits
are equivalent.

| Input | LF producer SHA-256 | Windows CRLF producer SHA-256 |
| --- | --- | --- |
| `reference.py` | `7af2fca800f9ccad7f2549c2ca8697fd1ea6c3e8df5285238efc66a77e4f14e7` | `d38c3db33a7f857aa4a9935d691d08497e0d827d7a370ca8444bf2a6d19b2a2c` |
| `reference-fixture.c` | `fb79b37837f6544cbc8bb96f259eedc9213d55cce42f5f2792733991f5beda99` | `f98f2a621e630ec8bccc68a72c903703e90907d006e7548dc255e25b56e39e17` |

[The bounded record verifier](verify-records.py) reads each historical attempt's
inputs at its own recorded commit. It verifies the main source audit against
`fe170b53061a9e11847d7a3ac0a47d42e629b26b`, independently of current documentation
edits. It also checks current experiment producers, native observation/resource
digests, the leak-free semantic negative control, PE identity against RTP.1a,
hydrated references, and byte-identical composition/comparison replays.

```sh
python3 -B docs/research/runtime-stateful-qualification/verify-records.py \
  --output build/tmp/rtp2b-record-checks/results.json
```

An already-present pinned v12 source checkout can additionally be supplied with
`--mingw` to rehash the four additional contract-source files and implementation.
The verifier performs no downloads. Explicitly named Darwin receipts are checked
when present; missing receipts are recorded as not checked. Generated object,
executable and proprietary runtime bytes are not part of the PR, so this check
does not claim to rebuild or locally rehash those omitted artifacts. Recorded
sanitizer failures and earlier incomplete captures remain their original results.
