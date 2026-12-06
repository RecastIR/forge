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
| Characterization | Registration during callback, cross-table registration, nested same table, nested registration/execution, nested other table. | Captures implementation-specific reentry. A second execute without reinitialization is used only in the explicitly labeled registration-during case to observe a retained detached batch. No such behavior becomes a public precondition guarantee. |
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
