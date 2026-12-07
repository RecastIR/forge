# IO.1a upstream sources and resource contracts

Research date: 2026-12-07. This inventory supports the [canonical research report](../guest-resource-architecture.md); it does not adopt architecture. Microsoft documents establish API contracts; source inspections below establish implementation examples, not Windows conformance. No upstream code was copied into Forge. This inventory records documentation and source inspection; native execution results are recorded separately in the [qualification record](README.md).

## Consequential constraints and counterexamples

1. **A handle entry is not the object.** Ordinary kernel handles belong to a process, carry type-specific granted rights, and can refer to the same shared object with different grants. Process termination retires that process's handles; another process's handles can keep an object alive. A process/thread observation handle can survive execution termination. These are distinct lifetimes. [W01] [W03] [W19]

2. **Duplicate is not independent open.** Duplicated file handles share the file position and object state. A new `CreateFile` establishes a distinct open instance, even for the same filesystem file. File identity is not open-instance identity: volume serial plus file ID can establish file identity without establishing shared file position. [W02] [W12] [W22]

3. **Closing a handle, semantic cleanup, and final destruction are separate events.** Windows drivers receive cleanup when the last handle is gone, but close only when the last reference is released. An I/O request may still retain the file object. Retention prevents premature destruction; it does not promise that every new operation remains legal after cleanup. Resource-family last-handle cleanup therefore cannot be replaced by a sole final-refcount destructor. [W04] [W05]

4. **Retention carries no new grant.** Lookup needs process scope, family/type, required operation rights, and a lifetime guarantee. Windows `ObReferenceObjectByHandle` combines validation and reference acquisition, but the returned object reference is a kernel mechanism, not a suggestion that Forge expose pointers. Keeping an object alive is distinct from keeping the guest process, guest thread, mapping, or execution admission alive. [W05]; inference for Forge.

5. **Duplication rights are type-specific.** Some objects permit rights amplification; a read-only file handle cannot become read/write through duplication. Retention itself grants no new authority. [W02]

6. **Rollback must preserve prescribed guest effects.** `DUPLICATE_CLOSE_SOURCE` closes its source even when duplication reports failure. Release new private acquisitions without restoring that source. [W02]

7. **Stale-value rejection is an internal safety issue and an ABI policy issue.** Winsock explicitly permits immediate descriptor reuse, so an old number is not guaranteed to fail. A retained internal reference must never silently reacquire by guest number and bind to a replacement object. An internal identity/generation may protect this without promising permanently unique guest-visible values. [W08; Wine slot reuse below]

8. **Wait-after-close is not a compatibility promise.** `WaitForSingleObject` documents undefined behavior if the waited-on handle closes while the wait is pending. IO-R15 should test safe internal retention with deterministic barriers, and separately label any Windows close-during-wait observation unsupported/undefined. Do not turn one observed race into a Windows requirement. [W06]

9. **A native duplicate isolates close ownership, not native state.** Darwin `dup` shares file offset and status flags including append/nonblocking/asynchronous I/O. Close-on-exec is per descriptor. Forge may close its owned duplicate without closing the embedding application's original descriptor, but changing shared flags or consuming bytes/advancing position can still affect the application. The embedding contract needs explicit admitted shared effects. [P01] [P02]

10. **Neither native nor Windows values have a universal close API.** `CloseHandle` is not the socket close operation; registry keys and find handles also have distinct documented close APIs. `SetHandleInformation` accepts socket handles, illustrating API overlap without universal lifecycle semantics. Winsock shared-socket state survives individual descriptors; `shutdown` changes transport behavior without destroying the descriptor. [W03] [W07] [W08] [W09] [W10]

11. **Cancellation requested is not completion observed.** `closesocket` initiates cancellation and can return before completion notifications. Outstanding operation resources, including `OVERLAPPED`, remain needed. `CancelIoEx` similarly does not wait, and a request may complete normally instead of being canceled. IO.1b must distinguish admitted, cancel-requested, native-completed, guest-delivered, and reclaimed states as needed, without IO.1a implementing that engine. [W08] [W18]

12. **Cross-width handles have a real Windows constraint.** Microsoft documents low-32-bit significance for cross-bitness Windows handle sharing with truncation/sign extension. Current Forge bit-63 standard handles are a limited x64 implementation convention, not evidence for a general Windows-compatible encoding. Keep wide internal identity independent of ABI encoding; decide future general encoding with ARCH and named consumers. Do not claim the Microsoft statement covers every third-party opaque API token. [W11]

13. **CRT transfer is layered ownership, not parallel close authority.** Successful `_open_osfhandle` transfers the Win32 handle to a CRT descriptor; `_get_osfhandle` borrows that handle. Successful `_fdopen` gives the resulting stream the descriptor's close responsibility. `fclose` then closes stream, descriptor and platform handle. Two independently closable streams should start with duplicated descriptors, rather than two uncoordinated owners of one descriptor. Exact failure semantics must be qualified for the selected runtime. [W24] [W25] [W26] [W27]

14. **CRT occurrence identity matters.** Identical small descriptor integers in two CRT instances do not identify the same CRT descriptor. Microsoft warns against moving CRT state across distinct CRT copies. In a Forge provider, preserve the documented guest handle bits at API boundaries while tracking the ownership obligation internally; do not invalidate the guest platform handle merely because its close responsibility moved into the CRT. [W28]; inference for Forge.

15. **Address-backed synchronization is a counterexample to a universal handle manager.** A critical section lives in caller-allocated memory, is process-local, and lacks the mutex abandonment observation. Memory allocation, critical-section identity, and kernel handle lookup should not be forced through one numeric handle namespace. [W20]

16. **Standard selections do not create new handle references.** `GetStdHandle` returns the stored process-table value; neither it nor `SetStdHandle` validates the stored handle. Replacement guidance explicitly sets the new value and then closes the old handle. Therefore a future standard-selection slot must not keep a closed ordinary handle operational, automatically close the replaced value, or automatically duplicate the selected handle. Cached values can remain after replacement or explicit close. The current Forge three-owning-slot implementation can remain correct for its admitted profile without becoming this future ordinary-handle model. [W29] [W30]

## Authoritative contract inventory

Sources were retrieved live on the research date. Microsoft pages are mutable documentation, not source snapshots or proof that a particular runtime binary was executed.

| ID | Source | Contract used and scope |
|---|---|---|
| W01 | [Kernel Objects](https://learn.microsoft.com/en-us/windows/win32/sysinfo/kernel-objects) | Process-scoped handles; per-handle rights; multiple references to shared object. Published limits are not a mandate to preallocate that capacity. |
| W02 | [DuplicateHandle](https://learn.microsoft.com/en-us/windows/win32/api/handleapi/nf-handleapi-duplicatehandle) | Duplication, transfer effects and family exceptions; see constraints 2, 5, 6 and 12. |
| W03 | [CloseHandle](https://learn.microsoft.com/en-us/windows/win32/api/handleapi/nf-handleapi-closehandle) | Handle retirement; process/thread close is not termination; live views survive mapping-handle close; socket/registry/find exceptions; debugger-dependent invalid-handle exceptions. |
| W04 | [Errors in Handling Cleanup and Close Operations](https://learn.microsoft.com/en-us/windows-hardware/drivers/kernel/errors-in-handling-cleanup-and-close-operations) | Last-handle cleanup versus last-reference destruction; outstanding I/O can retain file object after cleanup. Driver evidence informs lifetime boundaries, not a requirement for Forge IRPs. |
| W05 | [ObReferenceObjectByHandle](https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/wdm/nf-wdm-obreferenceobjectbyhandle) | Type and granted-access validation plus reference acquisition; release with ObDereferenceObject. |
| W06 | [WaitForSingleObject](https://learn.microsoft.com/en-us/windows/win32/api/synchapi/nf-synchapi-waitforsingleobject) | SYNCHRONIZE right; close-during-wait undefined; mutex owner death can produce WAIT_ABANDONED. |
| W07 | [SetHandleInformation](https://learn.microsoft.com/en-us/windows/win32/api/handleapi/nf-handleapi-sethandleinformation) | Per-handle inheritance/protect-from-close flags; supported families overlap with socket APIs. |
| W08 | [closesocket](https://learn.microsoft.com/en-us/windows/win32/api/winsock/nf-winsock-closesocket) | Winsock closure, immediate reuse, concurrent-close prohibition, pending cancellation/completion lifetime. Linger can alter success/failure behavior; do not equate every failed close with retirement. |
| W09 | [WSADuplicateSocketW](https://learn.microsoft.com/en-us/windows/win32/api/winsock2/nf-winsock2-wsaduplicatesocketw) | Targeted single-use protocol-information handoff; shared socket state; individual descriptor close; final descriptor ends shared socket. |
| W10 | [shutdown](https://learn.microsoft.com/en-us/windows/win32/api/winsock2/nf-winsock2-shutdown) | Changes allowed send/receive operations without closing descriptor or releasing all socket resources. |
| W11 | [32/64-bit Interprocess Communication](https://learn.microsoft.com/en-us/windows/win32/winprog64/interprocess-communication) | Low 32 bits and sign extension/truncation for shareable Windows handles. Scope must not expand to arbitrary opaque tokens. |
| W12 | [File Pointers](https://learn.microsoft.com/en-us/windows/win32/fileio/file-pointers) | An open file's sequential position advances through synchronous reads/writes; independent opens start separately. Overlapped-position behavior needs its own profile. |
| W13 | [CreateFileW](https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-createfilew) | Requested access and sharing are separate; compatible sharing must be checked against existing opens; zero requested access can admit metadata queries. Host POSIX permissions alone do not implement these rules. |
| W14 | [Closing a File Mapping Object](https://learn.microsoft.com/en-us/windows/win32/memory/closing-a-file-mapping-object) | View lifetime is distinct from handle lifetime; unmap invalidates guest mapping; closing file and mapping handles can succeed while views remain. |
| W15 | [GetCurrentProcess](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-getcurrentprocess) | Context-relative pseudo handle currently -1; no close obligation; duplication produces ordinary handle. The same bits can be INVALID_HANDLE_VALUE in another API context. |
| W16 | [IRP_MJ_CLEANUP](https://learn.microsoft.com/en-us/windows-hardware/drivers/kernel/irp-mj-cleanup) | Final-handle notification can precede operation release; process-specific cleanup and request cancellation. |
| W17 | [IRP_MJ_CLOSE](https://learn.microsoft.com/en-us/windows-hardware/drivers/kernel/irp-mj-close) | Final release follows completed/canceled I/O; final destructor context need not be original process context. |
| W18 | [CancelIoEx](https://learn.microsoft.com/en-us/windows/win32/api/ioapiset/nf-ioapiset-cancelioex) | Cancellation requests do not synchronously drain operations; completion races and OVERLAPPED lifetime remain. |
| W19 | [Terminating a Process](https://learn.microsoft.com/en-us/windows/win32/procthread/terminating-a-process) and [Process Handles and Identifiers](https://learn.microsoft.com/en-us/windows/win32/procthread/process-handles-and-identifiers) | Terminating execution closes local references but shared objects can remain; observation handles and process IDs have distinct validity intervals. |
| W20 | [Critical Section Objects](https://learn.microsoft.com/en-us/windows/win32/sync/critical-section-objects) | Guest-storage-based process-local synchronization; not a generic kernel-handle family. |
| W21 | [I/O Completion Ports](https://learn.microsoft.com/en-us/windows/win32/fileio/i-o-completion-ports) | Shared queue plus file/socket association and completion state; not equivalent to readiness or a bare fd. |
| W22 | [FILE_ID_INFO](https://learn.microsoft.com/en-us/windows/win32/api/winbase/ns-winbase-file_id_info) | Filesystem identity uses volume serial and file ID; separate from numeric handles and open instances. |
| W23 | [CreatePipe](https://learn.microsoft.com/en-us/windows/win32/api/namedpipeapi/nf-namedpipeapi-createpipe) | Separate reader/writer endpoints and inheritable references. Precise EOF needs the ReadFile/anonymous-pipe contract and native fixture. |
| W24 | [_open_osfhandle (MSVC 170 view)](https://learn.microsoft.com/en-us/cpp/c-runtime-library/reference/open-osfhandle?view=msvc-170) | Handle close responsibility transfers to CRT descriptor on successful adoption. |
| W25 | [_get_osfhandle (MSVC 170 view)](https://learn.microsoft.com/en-us/cpp/c-runtime-library/reference/get-osfhandle?view=msvc-170) | Returned handle is borrowed; invalid-parameter and no-console -2 behavior require selected-profile care. |
| W26 | [_fdopen, _wfdopen (MSVC 170 view)](https://learn.microsoft.com/en-us/cpp/c-runtime-library/reference/fdopen-wfdopen?view=msvc-170) | Successful stream association owns descriptor; fclose closes it. |
| W27 | [_dup, _dup2 (MSVC 170 view)](https://learn.microsoft.com/en-us/cpp/c-runtime-library/reference/dup-dup2?view=msvc-170) | Independent CRT descriptor references; dup2 replaces target descriptor; access remains as admitted. |
| W28 | [CRT Objects Across DLL Boundaries](https://learn.microsoft.com/en-us/cpp/c-runtime-library/potential-errors-passing-crt-objects-across-dll-boundaries?view=msvc-170) | Separate CRT copies have separate state; FILE and runtime-owned objects cannot be freely passed across occurrences. |
| W29 | [GetStdHandle](https://learn.microsoft.com/en-us/windows/console/getstdhandle) | Returns a stored value copy, no validation, explicit close is process-wide, replacement requires separately closing the old handle. This supports non-retaining standard selections. |
| W30 | [SetStdHandle](https://learn.microsoft.com/en-us/windows/console/setstdhandle) | Changes the selected value used by future GetStdHandle calls; no new duplication/close obligation. Read alongside W29 disposal rules. |
| P01 | [Apple archived dup(2)](https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/dup.2.html) | Shared offset/status, distinct descriptor slot, close-on-exec cleared for dup; corroborated by pinned XNU source. Archive is not native ARM64 execution evidence. |
| P02 | [Apple archived fcntl(2)](https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/fcntl.2.html) | Descriptor flags versus shared open status flags, duplicate access mode. |
| P03 | [Apple archived close(2)](https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/close.2.html) | Removes per-process descriptor; underlying reference lifetime and close errors. EINTR retry policy requires modern target-specific qualification. |
| P04 | [Apple Mach Overview](https://developer.apple.com/library/archive/documentation/Darwin/Conceptual/KernelProgramming/Mach/Mach.html) | Task-local port right namespaces, send/receive rights, shared memory objects. Non-fd resources require type-specific ownership wrappers. |
| P05 | [Linux file management documentation](https://docs.kernel.org/filesystems/files.html) | fdtable/object references and publication synchronization; source-pinned version below preferred for reproducibility. |

## Open-source architecture and reuse inventory

All commit IDs were resolved through GitHub and the listed files inspected. Release names identify the snapshot, not a recommendation to use old versions in production. A license label here is source inventory, not a complete distribution/legal assessment.

### U01 — Wine 10.0

Commit: `b073859675060c9211fcbccfd90e4e87520dc2c2`.

Files:

- [server/handle.c](https://github.com/wine-mirror/wine/blob/b073859675060c9211fcbccfd90e4e87520dc2c2/server/handle.c)
- [server/object.h](https://github.com/wine-mirror/wine/blob/b073859675060c9211fcbccfd90e4e87520dc2c2/server/object.h)
- [server/fd.c](https://github.com/wine-mirror/wine/blob/b073859675060c9211fcbccfd90e4e87520dc2c2/server/fd.c)
- [server/main.c](https://github.com/wine-mirror/wine/blob/b073859675060c9211fcbccfd90e4e87520dc2c2/server/main.c)
- [LICENSE](https://github.com/wine-mirror/wine/blob/b073859675060c9211fcbccfd90e4e87520dc2c2/LICENSE)

Per-process handle entries carry object pointer and access/attributes. Allocation references the object; lookup checks access/type and returns a reference; close frees the entry and separately drops handle/object counts. Freed slots are reusable. The object operations distinguish per-handle close from final destruction. `fd` carries native fd plus sharing/options, async queues and completion association; inode/device records provide a different identity domain. Native close can be deferred to maintain file/lock semantics. The server owns cross-process metadata mediation, with native client mechanisms elsewhere.

**Forge use:** strong evidence for separating entries, objects, opens, filesystem identity and native ownership; not grounds to introduce a compatibility server. Direct extraction would drag request protocol, security, waits, async and namespace dependencies into Forge. Reviewed files are LGPL-2.1-or-later. Recommend architectural reference only; separately qualify any narrowly selected component.

### U02 — ReactOS object manager

Resolved `0.4.15-release` branch snapshot: `22fb3bb2c1d8196cf501edbb49b3814739f7b016`. Use SHA because branch can move.

- [ntoskrnl/ob/obhandle.c](https://github.com/reactos/reactos/blob/22fb3bb2c1d8196cf501edbb49b3814739f7b016/ntoskrnl/ob/obhandle.c)
- [ntoskrnl/ob/oblife.c](https://github.com/reactos/reactos/blob/22fb3bb2c1d8196cf501edbb49b3814739f7b016/ntoskrnl/ob/oblife.c)
- [ntoskrnl/ob/obref.c](https://github.com/reactos/reactos/blob/22fb3bb2c1d8196cf501edbb49b3814739f7b016/ntoskrnl/ob/obref.c)

Object headers maintain separate pointer and handle counts, with type-specific close/delete behavior. Handle lookup participates in handle-table locking and critical-region protocols before incrementing the pointer count. Creation initializes one private reference and zero handles before publication. Object deletion dispatches through object-type callbacks. Granted-access checks and process-handle-table protection mediate kernel authority; there is no independent native-host descriptor layer in this operating-system kernel. This demonstrates why copying only a reference count misses surrounding publication/access/synchronization contracts.

**Forge use:** contract comparison, especially final-handle versus final-reference phases. Full object-manager reuse entails NT kernel allocation, security, execution levels, object types and handle tables. Too large for present AOT requirements. These files identify GPL licensing in their headers; no extraction recommended. ReactOS behavior is an implementation comparator, never a substitute Windows oracle.

### U03 — XNU / Darwin

Tag `xnu-11417.121.6`, commit `a1e26a70f38d1d7daa7b49b258e2f8538ad81650`.

- [bsd/sys/file_internal.h](https://github.com/apple-oss-distributions/xnu/blob/a1e26a70f38d1d7daa7b49b258e2f8538ad81650/bsd/sys/file_internal.h)
- [bsd/kern/kern_descrip.c](https://github.com/apple-oss-distributions/xnu/blob/a1e26a70f38d1d7daa7b49b258e2f8538ad81650/bsd/kern/kern_descrip.c)

A process descriptor points to `fileproc`, which references shared `fileglob`; the latter holds reference count, shared status, offset, operations and backing pointer. `finishdup` retains the fileglob and publishes a new fileproc. `fp_lookup` retains I/O access under process descriptor protection. Separate locks protect table and resource state. The source contains native permission/MAC checks; these do not implement Windows access grants.

**Forge use:** invoke supported native APIs through existing backend-owned RAII wrappers, with documented shared-state effects. Do not copy kernel tables or depend on private XNU layouts. These inspected files carry APSL-2.0 notices with additional inherited notices; file-specific audit would be required for reuse. Mach rights need other wrappers; no universal `Descriptor` superclass follows from common ownership principles. Source inspection does not establish tested behavior on the chosen macOS ARM64 image.

### U04 — Linux 6.12

Tag `v6.12`, commit `adc218676eef25575469234709c2d87185ca223a`.

- [Documentation/filesystems/files.rst](https://github.com/torvalds/linux/blob/adc218676eef25575469234709c2d87185ca223a/Documentation/filesystems/files.rst)
- [fs/file.c](https://github.com/torvalds/linux/blob/adc218676eef25575469234709c2d87185ca223a/fs/file.c)
- [fs/file_table.c](https://github.com/torvalds/linux/blob/adc218676eef25575469234709c2d87185ca223a/fs/file_table.c)

The documented model separates task-shared descriptor tables and referenced `struct file` objects. Table updates use the table lock; lock-free readers use RCU and dedicated reference-acquiring lookup. It explicitly warns that incrementing a reused object's refcount is insufficient without validating the observed pointer across acquisition. `fd_install` publishes a file; `close_fd` detaches it under the table lock and calls close after unlocking. Final `fput` releases object-specific state and native credentials, sometimes through deferred work. Kernel security hooks participate in allocation/free; Windows access masks are outside this native model.

**Forge use:** counterexample to treating atomic refcounts as a complete lookup/close solution. Adopt a clear lookup/retire linearization boundary; do not import kernel RCU or SLAB rules absent demonstrated need. GPL-2.0 marked documentation and kernel implementation context. Linux experiments corroborate portable mechanisms only, not Darwin close or mapping semantics.

### U05 — QEMU 9.2.0

Tag `v9.2.0`, commit `ae35f033b874c627d81d51070187fbf55f0bf1a7`.

- [semihosting/guestfd.c](https://github.com/qemu/qemu/blob/ae35f033b874c627d81d51070187fbf55f0bf1a7/semihosting/guestfd.c)
- [linux-user/fd-trans.h](https://github.com/qemu/qemu/blob/ae35f033b874c627d81d51070187fbf55f0bf1a7/linux-user/fd-trans.h)
- [linux-user/syscall.c](https://github.com/qemu/qemu/blob/ae35f033b874c627d81d51070187fbf55f0bf1a7/linux-user/syscall.c)

Two different models matter. Semihosting allocates guest slots mapped to host/GDB/static resources; deallocation only releases the slot and does not itself close the host fd. Its borrowed entry pointer is invalidated by allocation/deallocation. Linux-user often passes native fd values through and maintains a locked fd translation-metadata table; close/dup update metadata around native calls. It is not evidence that every QEMU mode virtualizes descriptors into distinct numbers.

**Forge use:** reusable ideas about explicit mediation and family-specific metadata, with clear limits. Direct fd pass-through does not meet Forge's embedding/namespace contracts. Semihosting's invalidated raw borrows are unsuitable for future retained operations. Reviewed files are GPL-2.0-or-later and depend on QEMU infrastructure; reference only.

### U06 — Wine CRT

Wine source profile: same 10.0 SHA, [dlls/msvcrt/file.c](https://github.com/wine-mirror/wine/blob/b073859675060c9211fcbccfd90e4e87520dc2c2/dlls/msvcrt/file.c). Builds vary by `_MSVCR_VER`; there is no single universal FILE layout. Per-descriptor `ioinfo` owns Windows handle, modes and lock; streams hold descriptor numbers and buffering. `_dup2` obtains a platform duplicate; `_close` closes its handle with special standard-stream alias handling; `_open_osfhandle` adopts without duplicating; `fclose` releases buffer then descriptor. This is substantial provider-owned state, not a universal platform object hierarchy. LGPL-2.1-or-later: inspiration and test comparison, no source reuse selected.

### U07 — MinGW-w64

Tag `v12.0.0`, commit `819a6ec2ea87c19814b287e21d65e0dc7f05abba`: [ucrtbase.def.in](https://github.com/mingw-w64/mingw-w64/blob/819a6ec2ea87c19814b287e21d65e0dc7f05abba/mingw-w64-crt/lib-common/ucrtbase.def.in) lists `_close`, `_dup`, `_fdopen`, `_get_osfhandle`, `_open_osfhandle`, `fclose` as UCRT exports. These import declarations are not a reusable implementation of Microsoft's descriptor table. [COPYING](https://github.com/mingw-w64/mingw-w64/blob/819a6ec2ea87c19814b287e21d65e0dc7f05abba/COPYING) says default ZPL-2.1 with prominently marked public-domain/BSD/LGPL exceptions. Selection must be per component, not repository-wide blanket licensing.

## Suggested experimental constraints

These are research design inputs, including possible extensions. The
[qualification record](README.md) states which cases were actually executed and
which remain deferred; this list is not an execution or coverage claim.

- IO-R01/02/03: open the same temporary file twice plus one DuplicateHandle; show shared offset only for the duplicate, then close source and read through duplicate. Avoid asynchronous-position assumptions.
- IO-R04: duplicate a read/write file into read-only and attempt write; also use a synchronize-only event duplicate and show SetEvent denial while wait remains legal. Record exact error contract selected.
- IO-R05: keep ordinary invalid values, pseudo handles, wrong-type handles, and already-closed handles separate. Do not expect `(HANDLE)-1` to have the same meaning across APIs. Debugger attachment changes close-invalid observations.
- IO-R06: bounded loop records whether reuse occurred; absence of reuse is an observation, not a failure. Internal deterministic prototype can force a reused slot to prove a retained reference still identifies the original object.
- IO-R07: close file and mapping handles with a live mapped view, verify live bytes, then unmap. Do not claim persisted-on-disk effects without flush qualification.
- IO-R08/09: count owned duplicate endpoints; close one writer and verify no EOF until final writer closes. For native flags, modify only a private temporary pipe/file pair; never mutate embedding stdio as an experiment.
- IO-R11: select MSVC/UCRT explicitly; record compiler flags, runtime linkage and DLL version. Run successful adoption and borrowed getter; separate MinGW/MSVCRT evidence if tested. Failure-transfer behavior needs an explicit native test rather than inference from success docs.
- IO-R12: child process closes by termination while parent duplicate remains; observation handle itself survives terminated execution. This tests process reference retirement, not Forge guest cleanup by itself.
- IO-R13: use closesocket/shutdown and Winsock error channel; do not define unsupported CloseHandle(socket) behavior as a required ordinary failure.
- IO-R14: forced failure after each private acquisition validates rollback. Keep source-close duplication as separate prescribed-side-effect scenario.
- IO-R15: test metadata lookup plus retention under explicit synchronization. Do not run undefined Windows close-during-wait and report it as a mandatory semantic result.


[W01]: https://learn.microsoft.com/en-us/windows/win32/sysinfo/kernel-objects
[W02]: https://learn.microsoft.com/en-us/windows/win32/api/handleapi/nf-handleapi-duplicatehandle
[W03]: https://learn.microsoft.com/en-us/windows/win32/api/handleapi/nf-handleapi-closehandle
[W04]: https://learn.microsoft.com/en-us/windows-hardware/drivers/kernel/errors-in-handling-cleanup-and-close-operations
[W05]: https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/wdm/nf-wdm-obreferenceobjectbyhandle
[W06]: https://learn.microsoft.com/en-us/windows/win32/api/synchapi/nf-synchapi-waitforsingleobject
[W07]: https://learn.microsoft.com/en-us/windows/win32/api/handleapi/nf-handleapi-sethandleinformation
[W08]: https://learn.microsoft.com/en-us/windows/win32/api/winsock/nf-winsock-closesocket
[W09]: https://learn.microsoft.com/en-us/windows/win32/api/winsock2/nf-winsock2-wsaduplicatesocketw
[W10]: https://learn.microsoft.com/en-us/windows/win32/api/winsock2/nf-winsock2-shutdown
[W11]: https://learn.microsoft.com/en-us/windows/win32/winprog64/interprocess-communication
[W12]: https://learn.microsoft.com/en-us/windows/win32/fileio/file-pointers
[W13]: https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-createfilew
[W14]: https://learn.microsoft.com/en-us/windows/win32/memory/closing-a-file-mapping-object
[W15]: https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-getcurrentprocess
[W16]: https://learn.microsoft.com/en-us/windows-hardware/drivers/kernel/irp-mj-cleanup
[W17]: https://learn.microsoft.com/en-us/windows-hardware/drivers/kernel/irp-mj-close
[W18]: https://learn.microsoft.com/en-us/windows/win32/api/ioapiset/nf-ioapiset-cancelioex
[W19]: https://learn.microsoft.com/en-us/windows/win32/procthread/terminating-a-process
[W20]: https://learn.microsoft.com/en-us/windows/win32/sync/critical-section-objects
[W21]: https://learn.microsoft.com/en-us/windows/win32/fileio/i-o-completion-ports
[W22]: https://learn.microsoft.com/en-us/windows/win32/api/winbase/ns-winbase-file_id_info
[W23]: https://learn.microsoft.com/en-us/windows/win32/api/namedpipeapi/nf-namedpipeapi-createpipe
[W24]: https://learn.microsoft.com/en-us/cpp/c-runtime-library/reference/open-osfhandle?view=msvc-170
[W25]: https://learn.microsoft.com/en-us/cpp/c-runtime-library/reference/get-osfhandle?view=msvc-170
[W26]: https://learn.microsoft.com/en-us/cpp/c-runtime-library/reference/fdopen-wfdopen?view=msvc-170
[W27]: https://learn.microsoft.com/en-us/cpp/c-runtime-library/reference/dup-dup2?view=msvc-170
[W28]: https://learn.microsoft.com/en-us/cpp/c-runtime-library/potential-errors-passing-crt-objects-across-dll-boundaries?view=msvc-170
[W29]: https://learn.microsoft.com/en-us/windows/console/getstdhandle
[W30]: https://learn.microsoft.com/en-us/windows/console/setstdhandle
[P01]: https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/dup.2.html
[P02]: https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/fcntl.2.html
[P03]: https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/close.2.html
[P04]: https://developer.apple.com/library/archive/documentation/Darwin/Conceptual/KernelProgramming/Mach/Mach.html
[P05]: https://docs.kernel.org/filesystems/files.html
