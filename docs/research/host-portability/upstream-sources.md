# HOST.0 primary source inventory

## Scope and provenance

The pages below were read on **2026-12-08** for the
[Windows mechanism assessment](windows-mechanisms.md). They establish documented
platform/toolchain behavior, not execution evidence. No third-party code is copied
into this investigation. Titles, URLs and the specific consulted contracts are
retained so that a reviewer can distinguish a documented fact from a Forge
inference.

Microsoft Learn pages and LLVM's live documentation are mutable; the retrieval
date is not an immutable implementation revision. Their descriptions do not
establish that every released Windows version, SDK, driver or LLVM release behaves
identically. Native producers must retain their actual toolchain/SDK/OS identity,
command lines and observations. LLVM's live pages include development-version
documentation; the repository's configured toolchain remains authoritative for
production and has not been changed here.

All links are primary Microsoft or LLVM project documentation. Applicability is
bounded by the named API's minimum-version/flag restrictions and by HOST.0's
explicit admission profile. Source statements are paraphrased.

## Memory

### W01

[VirtualAlloc — Microsoft Learn](https://learn.microsoft.com/en-us/windows/win32/api/memoryapi/nf-memoryapi-virtualalloc)

Consulted parameters and remarks: native reservation versus commitment, initial
zero contents, commitment charge versus residency, repeated commit, address/page
rounding and GetSystemInfo discovery. Does not define Forge guest commitment.

### W02

[VirtualFree — Microsoft Learn](https://learn.microsoft.com/en-us/windows/win32/api/memoryapi/nf-memoryapi-virtualfree)

Consulted MEM_DECOMMIT/MEM_RELEASE, original-base/zero-size requirements and
reservation lifetime. Host physical decommit is not automatically the selected
guest logical decommit mechanism.

### W03

[VirtualProtect — Microsoft Learn](https://learn.microsoft.com/en-us/windows/win32/api/memoryapi/nf-memoryapi-virtualprotect)

Consulted committed-page requirement, no-change failure for uncommitted pages,
reserved-region limits, compatibility with mapped-view protections, PAGE_GUARD
and FlushInstructionCache responsibility. Provides native protection semantics,
not per-guest-alias permission authority.

### W04

[CreateFileMappingW — Microsoft Learn](https://learn.microsoft.com/en-us/windows/win32/api/memoryapi/nf-memoryapi-createfilemappingw)

Consulted pagefile-backed sections, protection ceilings and SEC_RESERVE/SEC_COMMIT.
The SEC_RESERVE section explicitly excludes later VirtualFree decommit/free of
committed section pages. This is the concrete reason to keep private and mapped
backing lifecycles distinct.

### W05

[MapViewOfFile — Microsoft Learn](https://learn.microsoft.com/en-us/windows/win32/api/memoryapi/nf-memoryapi-mapviewoffile)

Consulted view access, offset alignment, pagefile-backed mapping, local/remote
coherence limits, lack of guaranteed coherence with ordinary file I/O,
EXCEPTION_IN_PAGE_ERROR and storage/view lifetime. Native coherence is not a C++
or LLVM memory-model proof.

### W06

[SYSTEM_INFO — Microsoft Learn](https://learn.microsoft.com/en-us/windows/win32/api/sysinfoapi/ns-sysinfoapi-system_info)

Consulted dwPageSize, dwAllocationGranularity, processor architecture and native
address limits. The source distinguishes protection/commit granularity from
allocation-start granularity; a producer should record both actual values.

### W07

[VirtualAlloc2 — Microsoft Learn](https://learn.microsoft.com/en-us/windows/win32/api/memoryapi/nf-memoryapi-virtualalloc2)

Consulted extended address requirements, explicit-base restrictions, page-size
requirements and placeholder allocation options. Optional capability candidate;
not a baseline dependency or evidence of a successful native mapping.

### W08

[MapViewOfFile3 — Microsoft Learn](https://learn.microsoft.com/en-us/windows/win32/api/memoryapi/nf-memoryapi-mapviewoffile3)

Consulted native section views, normal 64 KiB offset/base constraints and exact
placeholder replacement requirements/relaxations. No claim that placeholder
APIs make original guest addresses safe native placements.

### W09

[UnmapViewOfFile — Microsoft Learn](https://learn.microsoft.com/en-us/windows/win32/api/memoryapi/nf-memoryapi-unmapviewoffile)

Consulted original mapped base, view invalidation, retained mapped-file lifetime
and lazy writeback. Unmapping, closing a section and closing a file are separate
owner obligations.

## Threads, execution and errors

### W10

[CreateThread — Microsoft Learn](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-createthread)

Consulted native thread entry/parameter, stack reservation versus commitment,
thread handle/ID and startup flags. This describes a native carrier, not Forge
guest thread admission.

### W11

[ExitThread — Microsoft Learn](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-exitthread)

Consulted thread-procedure return, C++ automatic-cleanup warning, last-thread
process termination, thread-object signaling and handle lifetime. Guest completion
and host object destruction remain separate concepts.

### W12

[ExitProcess — Microsoft Learn](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-exitprocess)

Consulted process/thread termination, library detach, handle closure, potential
detach-lock deadlock and CRT main return. Native process termination is not an
occurrence-local Forge service.

### W13

[SuspendThread — Microsoft Learn](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-suspendthread)

Consulted debugger purpose, suspend count, deadlock warning and recommendation
that a non-debugger target respond cooperatively to a signal. It does not
establish guest architectural state materialization.

### W14

[Thread Local Storage — Microsoft Learn](https://learn.microsoft.com/en-us/windows/win32/procthread/thread-local-storage)

Consulted native process-scoped indices and per-thread slots. Host TLS can route
a Forge association; guest process/thread TLS identity remains independent.
Static PE TLS and FLS are not qualified by this page.

### W15

[GetLastError — Microsoft Learn](https://learn.microsoft.com/en-us/windows/win32/api/errhandlingapi/nf-errhandlingapi-getlasterror)

Consulted per-thread state, immediate capture, success-side updates and
OS/driver-dependent error variation. The adapter must apply the specific guest
operation's update/preserve policy after capturing the native error.

### W26

[Synchronization Objects — Microsoft Learn](https://learn.microsoft.com/en-us/windows/win32/sync/synchronization-objects)

Consulted event, mutex, semaphore, waitable-timer, process/thread and overlapped
event distinctions. Native object availability is not a proof of guest wait,
abandonment or lifecycle semantics.

### W27

[WaitOnAddress — Microsoft Learn](https://learn.microsoft.com/en-us/windows/win32/api/synchapi/nf-synchapi-waitonaddress)

Consulted 1/2/4/8-byte comparisons, same-process wake operations, timeout and early
wakeup/recheck rules. A stable host address and lifetime are prerequisites.

### W28

[Vectored Exception Handling — Microsoft Learn](https://learn.microsoft.com/en-us/windows/win32/debug/vectored-exception-handling)

Consulted process exception observation independent of frame handlers and ordering
before stack unwinding. No inference that an observed native fault can safely
resume translated guest code.

### W29

[QueryPerformanceCounter — Microsoft Learn](https://learn.microsoft.com/en-us/windows/win32/api/profileapi/nf-profileapi-queryperformancecounter)

Consulted native interval-counter value and valid-parameter behavior. Guest clock
frequency, units and deterministic comparison policy need their own contract.

### W30

[Sleep — Microsoft Learn](https://learn.microsoft.com/en-us/windows/win32/api/synchapi/nf-synchapi-sleep)

Consulted zero, finite and infinite intervals, non-alertable wait, timing
granularity and lack of immediate scheduling guarantee after the interval.
Changing timer resolution is not recommended as an implicit backend action.

### W37

[_beginthread / _beginthreadex — Microsoft Learn](https://learn.microsoft.com/en-us/cpp/c-runtime-library/reference/beginthread-beginthreadex?view=msvc-170)

Consulted native CRT thread entry/cleanup and handle management. The selected
native C++/CRT implementation determines carrier setup; this does not delegate
guest CRT or guest thread state.

## Resources and operations

### W16

[CloseHandle — Microsoft Learn](https://learn.microsoft.com/en-us/windows/win32/api/handleapi/nf-handleapi-closehandle)

Consulted per-acquisition closure, family-specific disposal, sockets/FindClose
exceptions, live thread/process behavior and mapped-view lifetime. A generic
integer handle is not a universal owner.

### W17

[DuplicateHandle — Microsoft Learn](https://learn.microsoft.com/en-us/windows/win32/api/handleapi/nf-handleapi-duplicatehandle)

Consulted process context, pseudo-handle conversion, rights/inheritance,
DUPLICATE_CLOSE_SOURCE partial-effect rule and shared file position. Distinguish
duplicating an open from opening the same file again.

### W18

[CreateFileW — Microsoft Learn](https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-createfilew)

Consulted paths, object families, access/share compatibility, creation dispositions,
flags and returned native owner. Native sharing admission does not define guest
namespace mapping or compatibility-version policy.

### W19

[DeleteFileW — Microsoft Learn](https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-deletefilew)

Consulted sharing constraints, deletion on close, POSIX-delete distinction and
symbolic-link behavior. No universal equivalence is assumed across deletion APIs,
filesystems or guest Windows profiles.

### W20

[ReadFile — Microsoft Learn](https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-readfile)

Consulted synchronous/asynchronous selection, byte-count output, pending outcome,
stable buffer lifetime and unique OVERLAPPED requirements. Native data/count
publication must be adapted to original guest memory bindings.

### W21

[closesocket — Microsoft Learn](https://learn.microsoft.com/en-us/windows/win32/api/winsock2/nf-winsock2-closesocket)

Consulted socket-specific errors/disposal, immediate numeric reuse, linger,
canceled pending I/O and completion after close returns. Guest close, transport
lifetime and native operation settlement are distinct.

### W22

[CancelIoEx — Microsoft Learn](https://learn.microsoft.com/en-us/windows/win32/api/ioapiset/nf-ioapiset-cancelioex)

Consulted selected/all operations, nonwaiting cancellation request, normal/canceled/
other-error races and retained OVERLAPPED lifetime. Cancellation success is not
terminal completion.

### W23

[CreateIoCompletionPort — Microsoft Learn](https://learn.microsoft.com/en-us/windows/win32/api/ioapiset/nf-ioapiset-createiocompletionport)

Consulted creation versus association, overlapped endpoints, per-handle completion
key and process scope. Native IOCP is a mechanism; guest IOCP identity and queue
semantics require independent admission.

### W24

[GetQueuedCompletionStatus — Microsoft Learn](https://learn.microsoft.com/en-us/windows/win32/api/ioapiset/nf-ioapiset-getqueuedcompletionstatus)

Consulted packet fields, returned OVERLAPPED pointer, failed-operation packets
versus timeout, per-thread association and notification suppression. The returned
native pointer is not a guest callback target or guest-memory publication grant.

### W25

[CancelSynchronousIo — Microsoft Learn](https://learn.microsoft.com/en-us/windows/win32/api/ioapiset/nf-ioapiset-cancelsynchronousio)

Consulted native thread selection, access requirement, nonwaiting request and
completion-race outcomes. Guest thread/operation association must prevent
canceling unrelated work on a reused carrier.

## Compilation, ABI and native loading

### W31

[LoadLibraryExW — Microsoft Learn](https://learn.microsoft.com/en-us/windows/win32/api/libloaderapi/nf-libloaderapi-loadlibraryexw)

Consulted native module loading, path/search policy and differences for data-only
mapping. This is not a substitute for the Forge guest loader or translated
provider composition.

### W32

[GetProcAddress — Microsoft Learn](https://learn.microsoft.com/en-us/windows/win32/api/libloaderapi/nf-libloaderapi-getprocaddress)

Consulted host export function/data addresses, exact names/ordinals and optional
API discovery. Native addresses remain backend-private and signature-bound.

### W33

[x64 calling convention — Microsoft Learn](https://learn.microsoft.com/en-us/cpp/build/x64-calling-convention?view=msvc-170)

Consulted native integer/FP argument positions, home space, alignment, scalar/
aggregate results, nonvolatile registers and varargs. These native obligations
do not replace guest ABI enforcement in translated bodies.

### W34

[x64 exception handling — Microsoft Learn](https://learn.microsoft.com/en-us/cpp/build/exception-handling-x64?view=msvc-170)

Consulted RUNTIME_FUNCTION, .pdata/.xdata, image-relative function tables and
actual native prolog/stack description. Original guest tables cannot describe
newly optimized native frames automatically.

### W35

[Abstract Data Models — Microsoft Learn](https://learn.microsoft.com/en-us/windows/win32/winprog64/abstract-data-models)

Consulted ILP32 versus LLP64. Windows pointer expansion does not expand int/long;
guest structure layout must be explicit independently of host C++ types.

### W36

[/ENTRY — Microsoft Learn](https://learn.microsoft.com/en-us/cpp/build/reference/entry-entry-point-symbol?view=msvc-170)

Consulted linker entry selection and normal CRT startup choices. A custom raw
entry bypasses normal startup responsibilities; it is not CRT main.

### W38

[PE Format — Microsoft Learn](https://learn.microsoft.com/en-us/windows/win32/debug/pe-format)

Consulted COFF machine/object records, PE32+ image headers, sections, relocations
and exception/import metadata. Output verification must inspect the newly emitted
native image, separately from Forge's original guest PE parsing.

### L01

[Cross-compilation using Clang — LLVM](https://clang.llvm.org/docs/CrossCompilation.html)

Consulted explicit target triples, architecture/vendor/system/environment
components and the need for correct target tools, headers and libraries. A
cross-compiler does not supply a target SDK or establish native execution.

### L02

[MSVC compatibility — Clang/LLVM](https://clang.llvm.org/docs/MSVCCompatibility.html)

Consulted Windows ABI compatibility and the documented partial asynchronous SEH
support. Qualify the actual pinned toolchain; the live page is not evidence
that all Windows exception crossings work.

### L03

[Windows support — LLD/LLVM](https://lld.llvm.org/windows_support.html)

Consulted lld-link driver, link.exe-style options, import libraries, COFF archives,
DLLs, native exception metadata and debug output. Supports selecting a candidate
linker, not claiming a Forge Windows executable has run.

### L04

[LLVM Language Reference — data layout and calling conventions](https://llvm.org/docs/LangRef.html#data-layout)

Consulted the requirement that module data layout match the ultimate code generator,
host C calling convention and matching dynamic caller/callee conventions. Guest
data layout and runtime semantics are additional Forge contracts.
