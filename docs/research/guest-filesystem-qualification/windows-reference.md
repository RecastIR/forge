# Windows reference fixture: scope and interpretation

`windows.cpp` is an original native Windows x64 program. It does not link Forge,
call a translated guest, or establish Forge implementation conformance. Its
producer revision and source digest belong in the capture receipt; the FS.1
source-audit baseline is `34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f`.

The target reference profile is **local NTFS, ordinary case-insensitive Win32
lookup, Windows x64**. The fixture reports the actual OS build, native processor
architecture, pointer width, filesystem name, volume serial, volume capability
flags, component limit, drive type, compiler version and temporary directory.
`directory_case_configuration` records the actual directory's
`FileCaseSensitiveInfo` query, including failure. `FS-Q05.case_variant` is a
separate behavioral observation. A volume's `FILE_CASE_SENSITIVE_SEARCH`
capability flag alone does not establish the directory's active lookup behavior.

## Reproduction

Use PowerShell 7 with the x64 Visual Studio environment and the toolchain pinned
by the capture recipe. PowerShell 7 writes the redirected native stdout as UTF-8;
Windows PowerShell 5's default UTF-16 redirection is not the evidence format.
The initial recipe selects MSVC 14.44.35207 and Windows SDK 10.0.26100.0. Record
the actual `cl` version and commands even when requesting these versions.

```powershell
$source = 'docs/research/guest-filesystem-qualification/windows.cpp'
cl /nologo /std:c++20 /EHsc /W4 /WX /MD $source /Fe:fs-windows.exe
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
./fs-windows.exe > windows-raw.json
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
```

The evidence driver supplies an overall execution deadline and preserves stdout,
stderr and exit status. Every child process has its own five-second wait. No
native wait depends on a sleep or scheduler timing. Each child attempts its open
and exits before the parent advances the next close transition; those process
completion handshakes make FS-Q08 deterministic.

The fixture creates an exclusive private temporary directory using
`CreateDirectoryW`, tracks only its own finite file-name set, and deletes only
those names. The directory is removed after all scenario-owned handles leave
scope. Failed setup preserves a nonzero process result and partial JSON inventory;
it cannot become a qualified native result. Cleanup is best effort during
exception unwinding and explicitly checked on the successful path.

## Observation inventory and semantic questions

| Family | Native observations | Required interpretation and boundary |
| --- | --- | --- |
| FS-Q01 | Ten `CreateFileW` calls: all five dispositions against absent and four-byte existing files; returned handle validity, meaningful error, opened size, resulting existence/size/content. A conflicting `CREATE_ALWAYS` records failure and retained bytes. | The supplied read/write access and ordinary attributes define this matrix. It is not every access/attribute/disposition combination. Sharing rejection should precede truncation in the tested conflict. No unpublished Forge handle or output-fault experiment is involved. |
| FS-Q02 | Reads through independent opens and one duplicate; current positions; volume/file IDs; read after original close; explicit successful closes. | Independent opens can share object identity while retaining independent positions. Duplicates retain one open instance's position and lifetime. Native handle numbers are not compared as identity. |
| FS-Q03 | New requested write against existing read-only sharing; new share mode excluding existing read; repeated conflict after closing only one duplicate; success after final duplicate. Metadata access is tested with all-share and both zero-access/zero-share orderings. | Both compatibility directions matter. On the declared ordinary NTFS profile, both metadata-zero/share-zero orderings succeed; do not apply the data/delete sharing equation to an empty category. No mapped-file share constraints are exercised. |
| FS-Q04 | Hard link and same-directory rename with live handles; a classic open-target replacement attempt records rejection, the target's unchanged name-to-object binding, retained source/target bytes and both names' existence/size. After all source/target handles close, a second classic replacement records its result; the old object is reopened through its remaining hard link and compared with the rebound target. Separate default `DeleteFileW`, explicit classic `FileDispositionInfo`, and delete-on-close cases exercise original/duplicate/independent handles. Both deletion-call modes try `CREATE_NEW` before final old close and record old/new identity and data separately. | Continuous handle retention is tested across rename and the rejected replacement, not across successful classic replacement. The surviving hard-link name keeps old identity meaningful across closed-target replacement. Recreating a binding while an old duplicate survives must neither redirect that duplicate nor let its later close remove the new binding. IDs may repeat only after the old object's lifetime no longer pins them. Extended POSIX rename/disposition remains a separate gate. |
| FS-Q05 | Case variant, normal trailing dot/space, dot component and extended trailing dot; separately created NFC/NFD spellings; a name containing an unpaired UTF-16 surrogate. | These are native observations in the captured profile. No Unicode normalization or lossy conversion is performed on test names. The surrogate name never passes through the UTF-8 metadata encoder. Native acceptance does not require the initial Forge profile to admit it. |
| FS-Q06 | Zero reads/writes, short read, EOF, 64-bit seek above 4 GiB without allocating a large file, negative relative seek, position-based truncate, flush, append-only write, reduced-rights write failure, final content and explicit close. | Transfer counts are meaningful on the recorded successes. A failed reduced-rights write does not establish partial-write failure behavior. The large seek qualifies offset handling only, not a transfer at that offset. A successful flush is not a power-loss durability experiment. |
| FS-Q08 | Separate native processes attempt writes before any close, after original close, and after final duplicate close. A final child writes through a duplicate, closes the original, and exits with that duplicate deliberately left to native process retirement. Parent observes reopening and retained bytes. | This demonstrates Windows kernel coordination across native process occurrences and native retirement cleanup. It does not demonstrate coordination between separate Forge host processes on Darwin. Child exit codes are raw open error codes, zero on successful open/close, or `0x10000 | error` for a close failure. The retirement child intentionally exits with code 37. |

FS-Q07 is a Forge-specific model, not a Windows API race. The native fixture
does not pretend that a Windows `HANDLE` reveals Forge's pending-publication or
process-admission state.

### Defined values and variability

Errors are captured immediately after the native call. Successful `CREATE_ALWAYS`
and `OPEN_ALWAYS` retain their documented last-error result; other successful
`CreateFileW` calls emit `null` for that field. Successful Boolean APIs also emit
`null` for their error. Failed transfer counts and absent output structures are
not treated as defined observations. Auxiliary queries capture their own results
without replacing the already recorded call error.

Actual identities and the actual temporary path remain raw evidence. Validators
should compare identity relations within the capture, accept legitimate volume
and file-ID variability, and never demand a particular recycled identifier.
Case/Unicode/surrogate observations need the named filesystem profile and recorded
configuration; they are not universal assertions about all Windows filesystems.

### Deletion mode is an explicit part of the experiment

`delete_file_api` invokes `DeleteFileW` without an API-level mode selector.
`classic_disposition` instead opens a separate DELETE-granted handle, sets
`FILE_DISPOSITION_INFO.DeleteFile=TRUE` through `FileDispositionInfo`, and closes
that setter handle immediately. The retained original and duplicate are
independent data-access owners; they are not the setter subsequently used after
its disposition call. `delete_on_close` remains the separate creation-flag case.

The recorded Windows 10.0.20348/NTFS API-default call returned success and made
ordinary reopen fail with `ERROR_FILE_NOT_FOUND`, while a retained duplicate
continued reading the old byte. The current `DeleteFileW` documentation describes
both pending-deletion/access-denied and POSIX-style/file-not-found outcomes. The
fixture does not observe the API's internal information class or flags, so this
result is attributed to the captured API/build/filesystem profile, not to an
inferred internal flag or a universal Windows-version rollout. The explicit
classic control supplies a separate comparison.

Each deletion mode records `CREATE_NEW` while the old duplicate remains live.
Successful early recreation must have a different identity from that still-live
old object, and final old close must preserve the new binding. If recreation is
blocked by classic pending state, no new identity exists, and creation after final
old close must succeed. The early classic `CREATE_NEW` error has overlapping
delete-pending and existing-name conditions: the predicate admits only the
identified access-denied/file-exists/delete-pending failure categories, preserves
the exact raw code, and makes no universal precedence claim. `GetFileAttributesExW`
is separately characterized; metadata-query visibility is not substituted for
the ordinary-open or creation result.

## Authoritative contract sources

These sources were inspected on 2026-12-07. They are documentation, not a pinned
upstream implementation. The fixture is original code; no Microsoft, Wine or
ReactOS implementation was copied. No new licensing dependency is introduced.

| Source | Contract used and qualification limit |
| --- | --- |
| [CreateFileW](https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-createfilew) | Defines the disposition choices, two-way access/sharing compatibility, success errors for `CREATE_ALWAYS`/`OPEN_ALWAYS`, metadata-only desired access and delete-on-close flag. The bounded matrix does not cover hidden/system/read-only attributes, security descriptors, async flags, devices or remote paths. |
| [Creating and Opening Files](https://learn.microsoft.com/en-us/windows/win32/fileio/creating-and-opening-files) | Gives the two-open sharing compatibility examples and the role of requested access. Applies independently of the process that issued either open. |
| [DuplicateHandle](https://learn.microsoft.com/en-us/windows/win32/api/handleapi/nf-handleapi-duplicatehandle) | A duplicate refers to the original object and shares its current file position; separate opens provide independently positioned instances. No cross-process duplication or `DUPLICATE_CLOSE_SOURCE` failure ordering is qualified here. |
| [File Pointers](https://learn.microsoft.com/en-us/windows/win32/fileio/file-pointers) | Describes the 64-bit open-instance position, advancement by completed reads/writes and EOF behavior. The fixture uses synchronous calls with a null `OVERLAPPED`. |
| [BY_HANDLE_FILE_INFORMATION](https://learn.microsoft.com/en-us/windows/win32/api/fileapi/ns-fileapi-by_handle_file_information) | Volume plus file index identifies retained files on the reference machine; filesystem IDs can be reused over time. NTFS stability does not justify a permanent inode-style identity cache. ReFS's wider identity requirement is outside this profile. |
| [FILE_ID_INFO](https://learn.microsoft.com/en-us/windows/win32/api/winbase/ns-winbase-file_id_info) | Provides the volume-qualified 128-bit identity surface relevant to a later general identity API. This fixture uses the NTFS-qualified 64-bit `BY_HANDLE_FILE_INFORMATION` pair. |
| [Naming Files, Paths, and Namespaces](https://learn.microsoft.com/en-us/windows/win32/fileio/naming-a-file) | Drive-absolute, rooted, relative and drive-relative spellings have different resolution contexts. The `\\?\` and device namespaces cannot be treated as ordinary separator variants. |
| [Maximum Path Length Limitation](https://learn.microsoft.com/en-us/windows/win32/fileio/maximum-file-path-limitation) | Wide path processing does not call for Unicode normalization; extended prefixes change normal Win32 parsing, and long-path admission depends on API/process configuration. The fixture stays below ordinary path limits. |
| [SetFilePointerEx](https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-setfilepointerex) | Seeking beyond EOF need not extend the file; relative movements are signed and shared-position sequences need synchronization. The negative test uses `FILE_CURRENT`, avoiding `FILE_BEGIN`'s unsigned interpretation. |
| [SetEndOfFile](https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-setendoffile) | Uses the current position to truncate/extend; extension bytes are not specified by this API's contract. The fixture truncates only and asserts nothing about uninitialized extension bytes or mapped views. |
| [WriteFile](https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-writefile) | A zero-byte regular-file write does not change length. Append-only access is a separate behavior from seeking once to EOF. No atomicity across multiple concurrent append calls is inferred. |
| [FlushFileBuffers](https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-flushfilebuffers) and [File Caching](https://learn.microsoft.com/en-us/windows/win32/fileio/file-caching) | Completion of an ordinary write and flushing buffered information are different operations. The fixture records success but does not test storage hardware or power failure. |
| [DeleteFileW](https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-deletefilew) | Describes pending deletion with access-denied reopen and POSIX-style removal with file-not-found reopen. The fixture records the actual API-default outcome for the retained build rather than assuming which internal mode it selects. |
| [FILE_DISPOSITION_INFO](https://learn.microsoft.com/en-us/windows/win32/api/winbase/ns-winbase-file_disposition_info) and [SetFileInformationByHandle](https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-setfileinformationbyhandle) | Supply the explicitly selected classic disposition control and its DELETE access requirement. The setter is closed; other open instances and duplicated data handles expose lifetime/visibility separately. |
| [FILE_DISPOSITION_INFORMATION_EX](https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/ntddk/ns-ntddk-_file_disposition_information_ex) and [MS-FSCC FileDispositionInformationEx](https://learn.microsoft.com/en-us/openspecs/windows_protocols/ms-fscc/2e860264-018a-47b3-8555-565a13b35a45) | Extended POSIX disposition changes when the link leaves the visible namespace while other handles retain stream access. This is a separate future admission gate; it must not be conflated with the classic delete experiment. |
| [MoveFileExW](https://learn.microsoft.com/en-us/windows/win32/api/winbase/nf-winbase-movefileexw) | The fixture selects same-directory rename/replacement only and distinguishes an open-target rejection from replacement after all involved handles close. Cross-volume copy-and-delete has different effects and may succeed with the source retained; no generic transactional rollback claim follows. |
| [MS-FSA FileRenameInformation](https://learn.microsoft.com/en-us/openspecs/windows_protocols/ms-fsa/87f86c9b-6c2a-4803-84b7-131a74a434fa) | The classic rename algorithm rejects replacement when the target stream has an existing open and no applicable oplock break. This supplies the specific target-open boundary measured by the first replacement attempt. |
| [FILE_RENAME_INFORMATION](https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/ntifs/ns-ntifs-_file_rename_information) and [MS-FSCC FileRenameInformationEx](https://learn.microsoft.com/en-us/openspecs/windows_protocols/ms-fscc/4217551b-d2c0-42cb-9dc1-69a716cf6d0c) | Extended POSIX replacement explicitly permits an existing open target to be replaced while old handles remain valid and subsequent name opens find the new file. `MOVEFILE_REPLACE_EXISTING` alone does not establish that contract. These lower-level extended rules explain the experiment boundary; the fixture does not invoke them. |
| [FILE_INFO_BY_HANDLE_CLASS](https://learn.microsoft.com/en-us/windows/win32/api/minwinbase/ne-minwinbase-file_info_by_handle_class) | Names the directory case-sensitivity query class. Query errors remain evidence instead of silently substituting an assumed default. |

## Remaining Windows qualification gates

The retained receipt, not this source file's existence or compilation, determines
whether the chosen native profile was actually run. Other Windows versions,
case-sensitive NTFS directories, ReFS/FAT/remote filesystems, large-offset
transfers, allocation/disk-full partial effects, interrupted/blocking behavior,
concurrent append, close failures, directory enumeration, extended disposition,
cross-volume moves and file mappings require their own qualified consumers.
Guest output-memory faults and process retirement during unpublished acquisition
remain model/implementation obligations; native Windows calls here do not expose
those Forge boundaries.

### Preserved native failures

The initial producer `f925607bf2532e6e5f93f9b584d8ace5a4b98682` compiled with
`/W4 /WX` and ran on Windows 10.0.20348 x64 / local NTFS with the temporary
directory case flag zero. It preserved complete FS-Q01–FS-Q03 observations but
stopped in FS-Q04: `MoveFileExW(..., MOVEFILE_REPLACE_EXISTING)` returned false
with error 5 while the destination object still had open handles.

The original fixture had incorrectly treated successful open-target classic
replacement as a setup precondition. Inspection of the explicit extended POSIX
rename contract showed that assumption was too strong. The corrected fixture
records the classic rejection and its unchanged state, closes all involved
handles, and then measures closed-target replacement separately. The subsequent
old-object read is explicitly a **reopened hard-link handle**. No native result is
relabelled as success and no POSIX flag is silently substituted. The failed raw
output and receipt remain evidence at their original source revision; they are
not a successful Windows-profile qualification.

Producer `5aa4cbd3546a60032271209c25585af1420dddf7` then executed all seven
native families and cleaned its directory successfully. Semantic validation
rejected the assumed error 5 for the default `DeleteFileW` reopen: both its
original-open and duplicate-only phases actually returned error 2, and the old
duplicate still read byte `D`. In contrast, the creation-flag delete-on-close
case returned error 5 after the last duplicate of its deletion-bearing open
closed, while an independent data open remained live. The corrected producer
names those contracts separately and adds an explicit classic disposition
control plus early-recreation checks. This failed semantic receipt also remains
unchanged; successful native execution alone does not qualify the previously
assumed semantic profile.

## Memory and resource safety

Each ordinary file or process handle has one concrete move-only local owner.
Duplicates receive new native handle owners; function arguments borrow only for
the duration of the call. Explicit close consumes the owner once, and no closed
handle is passed to another API to infer stale-number behavior. Buffers are fixed
small arrays or owned strings with size-bounded calls. The one deliberately
unclosed child duplicate is transferred to Windows process termination, and the
parent waits for that process before observing release. Exception cleanup has no
guest callbacks. Native sanitizer coverage is separate from successful execution;
no sanitizer or leak-detector pass should be inferred from this fixture alone.
