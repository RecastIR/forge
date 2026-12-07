# FS.1 source inventory and reuse boundary

Research date: **2026-12-07**. Microsoft documents identify the investigated
Windows API/filesystem contracts. Apple documentation identifies host mechanisms;
archived manuals are not a certificate for a current Darwin build. Native
observations belong to the [capture record](README.md). The
[canonical report](../guest-filesystem-architecture.md) uses the IDs below.
No upstream source is copied or selected for production reuse.

## Contract inventory

| ID | Primary source | Specific use and limit |
| --- | --- | --- |
| W01 | [CreateFileW](https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-createfilew) | Open surface, access/share distinction, dispositions and selected success-error rules. Bounded regular-file subset only. |
| W02 | [DuplicateHandle](https://learn.microsoft.com/en-us/windows/win32/api/handleapi/nf-handleapi-duplicatehandle) | Same-open shared position, per-handle rights and duplicate/close composition. No concurrent-close experiment inferred. |
| W03 | [FILE_ID_INFO](https://learn.microsoft.com/en-us/windows/win32/api/winbase/ns-winbase-file_id_info) | Volume/file identity scope, independent of open-instance identity. |
| W04 | [BY_HANDLE_FILE_INFORMATION](https://learn.microsoft.com/en-us/windows/win32/api/fileapi/ns-fileapi-by_handle_file_information) | File-ID lifetime and reuse warning; native fixture uses 64-bit NTFS identity, not a ReFS claim. |
| W05 | [Naming files, paths and namespaces](https://learn.microsoft.com/en-us/windows/win32/fileio/naming-a-file) | DOS/device/extended/UNC recognition, reserved names and aliases. No .NET path helper substituted for Win32 contract. |
| W06 | [Maximum path length](https://learn.microsoft.com/en-us/windows/win32/fileio/maximum-file-path-limitation) | Length units, ordinary/extended distinction and opt-in behavior; proposed bound is narrower. |
| W07 | [File security and access rights](https://learn.microsoft.com/en-us/windows/win32/fileio/file-security-and-access-rights) | Guest access masks/security distinct from host permission bits. Full ACL fidelity deferred. |
| W08 | [Creating and opening files](https://learn.microsoft.com/en-us/windows/win32/fileio/creating-and-opening-files) | Bidirectional share compatibility and disposition effects. |
| W09 | [WriteFile](https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-writefile) | Counts, null writes, append surface and bounded transfer effects. No invented whole-request atomicity. |
| W10 | [File pointers](https://learn.microsoft.com/en-us/windows/win32/fileio/file-pointers) | Open-instance synchronous position. |
| W11 | [ReadFile](https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-readfile) | NULL-OVERLAPPED synchronous subcase, EOF/count and buffer lifetime. Async/pipe EOF rules are separate. |
| W12 | [SetFilePointerEx](https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-setfilepointerex) | Signed/unsigned interpretation, required access and beyond-EOF position. |
| W13 | [GetFileSizeEx](https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-getfilesizeex) | Size without cursor mutation; attributes/directory-permission access rule. |
| W14 | [SetEndOfFile](https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-setendoffile) | Size at current pointer, required write access, undefined extension contents and mapping boundary. |
| W15 | [FlushFileBuffers](https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-flushfilebuffers) | Explicit flush and access requirement; normal success is not a power-loss experiment. |
| W16 | [CloseHandle](https://learn.microsoft.com/en-us/windows/win32/api/handleapi/nf-handleapi-closehandle) | Binding closure and family limits; native close failures remain a host-specific question. |
| W17 | [DeleteFileW](https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-deletefilew) | Documents pending-deletion/access-denied and POSIX/file-not-found distinctions. Default API behavior is observed for the actual build, not assumed to select classic disposition. |
| W18 | [MS-FSCC FileDispositionInformationEx](https://learn.microsoft.com/en-us/openspecs/windows_protocols/ms-fscc/2e860264-018a-47b3-8555-565a13b35a45) | Optional POSIX disposition and link-removal timing; distinct from explicitly selected classic disposition. |
| W19 | [MoveFileExW](https://learn.microsoft.com/en-us/windows/win32/api/winbase/nf-winbase-movefileexw) | Same/cross-volume operation distinction and effects. |
| W20 | [File times](https://learn.microsoft.com/en-us/windows/win32/sysinfo/file-times) | Units, filesystem-dependent precision/update timing; no timestamp fixture is claimed here. |
| W21 | [FindFirstFileW](https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-findfirstfilew) | Future owning search resource, ordering/wildcards and defined outputs. Enumeration deferred. |
| W22 | [Forge runtime-provider architecture](../../runtime-provider-architecture.md) and [IO.1a CRT inventory](../guest-resource-qualification/upstream-sources.md) | Existing provider/descriptor/FILE ownership boundary; selected CRT transfer APIs need separate qualification. |
| W23 | [MS-FSA sharing algorithm](https://learn.microsoft.com/en-us/openspecs/windows_protocols/ms-fsa/8c0e3f4f-0729-49f4-a14d-7f7add593819) | Both opens participate in R/W/D checks only with data/execute/append/delete access. Metadata-only exception is not inferred from generic bit arithmetic. Filesystem algorithm also includes permission/oplock context not modeled here. |
| W24 | [FILE_RENAME_INFORMATION](https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/ntifs/ns-ntifs-_file_rename_information) | FILE_RENAME_POSIX_SEMANTICS explicitly permits replacement of an open destination while preserving existing handles. Do not transfer that optional contract to classic MoveFileExW replacement. The initial NTFS failure led to a corrected bounded experiment, not removal of a failed run. |
| W25 | [MS-FSA FileRenameInformation](https://learn.microsoft.com/en-us/openspecs/windows_protocols/ms-fsa/87f86c9b-6c2a-4803-84b7-131a74a434fa) | Classic target-open replacement restrictions and same-volume ordering; the bounded fixture does not request oplocks. [MS-FSCC's status summary](https://learn.microsoft.com/en-us/openspecs/windows_protocols/ms-fscc/1d2673a8-8fb9-4868-920a-775ccaa30cf8) also names an open replacement target as an access-denied condition. |
| W26 | [FILE_DISPOSITION_INFO](https://learn.microsoft.com/en-us/windows/win32/api/winbase/ns-winbase-file_disposition_info) and [SetFileInformationByHandle](https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-setfileinformationbyhandle) | Explicit classic disposition selector, structure and DELETE grant; separately measured against default DeleteFileW and delete-on-close. No private implementation flag is inferred. |
| A01 | [Apple Disk Utility filesystem formats](https://support.apple.com/guide/disk-utility/file-system-formats-dsku19ed921c/mac) | APFS case variants; selected volume must still be observed. |
| A02 | [Apple archived fsync(2)](https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/fsync.2.html) | Host/device flush distinction and F_FULLFSYNC rationale. |
| P01 | [Apple archived open(2)](https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/open.2.html) | Acquisition/truncation/no-follow/append/atomic advisory-lock flags; openat behavior additionally measured by probe. |
| P02 | [Apple archived stat(2)](https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/stat.2.html) | Capability-based identity/type/size fields. Lifetime/reuse assumptions remain explicit. |
| P03 | [Apple archived write(2)](https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/write.2.html) | Positioned I/O, positive prefixes and interruption. |
| P04 | [Apple archived flock(2)](https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/flock.2.html) | Advisory coordination versus native actors. |
| P05 | [Apple archived close(2)](https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/close.2.html) | Close errors; not by itself an ownership table for current libc/kernel. |
| P06 | [Apple archived dup(2)](https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/dup.2.html) | Separate descriptor ownership with shared offset/status. |
| P07 | [Apple archived rename(2)](https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/rename.2.html) | Native same-filesystem name replacement; no general guest transaction. |

The [Windows reference notes](windows-reference.md) and
[host/path notes](host-paths.md) retain further API-specific fixture references,
including APFS Unicode guidance and the retired APFS FAQ. Documentation is mutable;
these links and retrieval date do not pretend to pin an operating-system binary.

## Upstream implementation inspection

### U01 — Wine 10.0, sharing before truncation

Pinned revision: `b073859675060c9211fcbccfd90e4e87520dc2c2`, matching IO.1a's
existing upstream baseline. Inspected
[server/fd.c](https://github.com/wine-mirror/wine/blob/b073859675060c9211fcbccfd90e4e87520dc2c2/server/fd.c):
`get_inode`, `check_sharing`, `open_fd` and the associated failure path.

The narrow question was whether userspace Windows sharing can be checked after
native object discovery but before truncation. This implementation acquires a
native descriptor, associates its device/inode with server state, checks sharing,
and only then applies an O_TRUNC request through `ftruncate`. `check_sharing`
handles both access/share directions and excludes pure metadata opens from its
ordinary share aggregation; it also contains mapping-specific constraints. Thus
it provides a concrete design precedent for separate object/open/share/native
state. It does not establish Forge's race safety, rollback or Windows fidelity.

The inspected file carries LGPL-2.1-or-later notices. Reuse would involve Wine's
server object/protocol/async/mapping dependencies and a separate license review;
FS.1 recommends architectural reference only. No code or algorithm text is copied.

### U02 — XNU, native close ownership ordering

Pinned revision: `f6217f891ac0bb64f3d375211650a4c1ff8ca1ea`,
`xnu-12377.1.9`. Inspected
[bsd/kern/kern_descrip.c](https://github.com/apple-oss-distributions/xnu/blob/f6217f891ac0bb64f3d375211650a4c1ff8ca1ea/bsd/kern/kern_descrip.c):
`close_nocancel` and `fp_close_and_unlock`. In this snapshot, descriptor-table
removal precedes final `fg_drop`, while earlier validation can fail before that
point. This supports a stage-specific native disposal contract and warns against
blindly retrying a numeric fd after an arbitrary error. It does not qualify the
deployed Darwin libc cancellation/interruption path. The file carries APSL 2.0
and historical notices; no implementation reuse is selected. [Detailed scope](host-paths.md#close-ownership-pinned-implementation-inspection)

## Reuse conclusion

Keep existing Forge checked-memory, invocation, catalogue, historical-evidence and
concrete native-owner patterns. Extend them only for an actual file consumer.
Native ownership/capability helpers can be shared; Windows path, share, delete,
rights, errors and provider FILE state remain their owners' policies. Neither
inspected upstream is proposed as a production dependency.
