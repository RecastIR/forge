# FS.1 host capability and path notes

This is supporting research for the [filesystem architecture proposal](../guest-filesystem-architecture.md).
The report owns the recommended guest profile. The [path corpus](path-corpus.json)
contains reviewable proposed admission examples, not results from a Forge path
resolver. `posix.cpp` characterizes native mechanisms; it does not implement a
Windows filesystem or a confinement boundary.

## Evidence and source boundaries

The host probe emits one `forge-fs-native-v1` JSON object. It records syscall
returns and immediate `errno` only when the return indicates failure. A successful
call has `error: null`; the process's unrelated previous error value is discarded.
File contents and observed directory names are recorded as hexadecimal bytes.
Native `st_dev` and `st_ino` are decimal strings so a JSON reader cannot round
64-bit identities through a floating-point representation. Their relationships,
not specific numeric values, are relevant. Directory names are sorted for
comparison; this deliberately makes no claim about native enumeration ordering.

The environment records `uname`, compiled architecture, compiler version,
`sizeof(off_t)`, filesystem type and mount flags. Darwin also records the mount
point. Q05 records actual case and canonical-equivalence behavior on the selected
filesystem. The capture driver adds source revision/hash and build/run commands.
Darwin builds record the selected SDK path and pass it explicitly as `-isysroot`,
following the repository's IO.1a capture mechanism; a compiler version alone
does not identify the header and SDK selection.
See the [qualification record](README.md) for which profiles were actually run.
Do not infer an APFS result from a Linux portability receipt.

| Host profile | Required identifying evidence | What it can establish | Boundary |
| --- | --- | --- | --- |
| Darwin ARM64 / local APFS, case insensitive | Native architecture; OS/build and SDK/toolchain; `f_fstypename=apfs`; case alternate lookup succeeds and exclusive alternate creation conflicts; original directory spelling retained | The exact host's open/description/identity/path behavior for this bounded corpus | This is not an NTFS equivalence certificate; disk durability and arbitrary external namespace races are unqualified |
| Darwin ARM64 / local APFS, case sensitive | Same records, distinct selected volume; alternate case lookup misses and both names can be created | Need for an ASCII lookup/collision adapter before admitting that host profile | Normalization behavior remains a separate dimension; case-sensitive does not imply normalization-sensitive |
| Linux x86_64 / reported local filesystem | Actual Linux release and filesystem magic/name, compiler and observations | Probe portability, parser/validator exercises and native Linux mechanism characterization | Never Darwin qualification, even if all semantic predicates happen to match |
| Other filesystems or network mounts | Separately named filesystem, mount and server configuration | Nothing beyond their own observations until reviewed | No silent promotion from an APFS/NTFS receipt |

Apple explicitly offers case-sensitive and case-insensitive APFS variants.
Its current file guidance recommends accounting for both. The archived APFS FAQ
describes normalization-insensitive lookup with preservation of the original
filename spelling, and distinguishes early APFS variants. These documentation
facts motivate probing the selected volume; the retired FAQ is not a substitute
for a current capture. [H01], [H02], [H03]

## Path representation and host admission

The proposed first guest namespace reads bounded UTF-16 through MEM, checks the
terminator and surrogate structure, and admits ASCII components only. Valid
non-ASCII input is an unsupported profile case; ill-formed UTF-16 is malformed
input. Neither path may be repaired with replacement characters, locale-dependent
conversion or lossy transliteration. The internal parsed path preserves the
original component spellings; an ASCII-folded lookup key is derived state.

ASCII-only guest input alone is insufficient. An admitted mapped directory must
also have an unambiguous host naming domain. A case-sensitive host directory can
already contain `Data` and `data`. A case-insensitive host may have a non-ASCII name
whose native comparison collides with an ASCII spelling. Therefore a resolver
must inspect actual directory entries and establish that the relevant mapping
has representable, unique names under the admitted comparison policy. It cannot
silently choose the first entry. Non-ASCII or ill-formed host bytes encountered in
that admitted namespace require explicit rejection or a separately specified
invisible-name policy; FS.1 recommends rejection for the first profile.

Q05 creates `CaseProbe` and probes `caseprobe`, then uses composed `é` and
decomposed `e` plus combining acute accent. Both Unicode spellings remain outside
the proposed guest profile. The probe also attempts one invalid UTF-8 byte name.
These are host characterization experiments, not an instruction to normalize
guest names or to assume every filesystem accepts arbitrary bytes.

The first Windows path parser must recognize namespace prefixes **before**
ordinary separator or dot-component processing. `C:\file`, `C:file`, `\file`,
relative `file`, UNC, extended and device paths have different resolution
contexts. `C:file` cannot become `C:\file` by string replacement. Native pathname
strings remain host inputs after explicit guest interpretation, never the guest
namespace authority. [W01]

### Capability traversal and its limits

An acquired directory descriptor provides a concrete parent capability for
`openat`-style traversal. Every admitted intermediate component needs its own
directory/type/no-follow checks; `O_NOFOLLOW` on one final `open` does not exclude
symlinks in earlier components. Q05 retains a directory descriptor, renames its
name, installs another directory at that old name, and successfully opens the
original child relative to the retained descriptor. This illustrates the
difference between an acquired parent and a spelling. [H04]

For a final existing regular file, open without `O_TRUNC`, obtain identity and
type from the acquired descriptor, perform guest admission, and only then call
`ftruncate` if the selected disposition requires it. Q01 records that the
nontruncating open preserves size and that later truncation changes it. Reopening
the path after admission would lose the validated incarnation.

For creation, native exclusive creation is an externally visible namespace
effect. Q01 closes a successfully created but unpublished descriptor and confirms
that the name remains. A failed guest publication cannot claim that closing the
descriptor rolled creation back. Even a later attempted unlink would need an
identity check and its own failure/effect contract.

These capabilities narrow races; they do not complete a confinement design.
Concurrent rename can move an acquired directory outside a mapped tree. Existing
hard links can refer to an object exposed elsewhere. Mount changes, native actors,
case-fold lookup races, hostile object replacement, and writable aliases require
separate policy and enforcement. A private traversal scan is not atomic with a
subsequent native open against uncooperative actors. The first profile's
coordination domain and external-mutation exclusions must be explicit.

Do not use native `chdir` for guest current-directory changes. Independent guest
occurrences need independently owned namespace/current-directory state. The
probe itself uses a retained temporary-root descriptor and never changes its
native process working directory.

## Concrete native mechanism assessment

| Mechanism | Useful property | Semantic limitation |
| --- | --- | --- |
| `open`/`openat` without truncation, then `fstat` | Acquire a concrete object before any data-destruction decision | Native access acquisition can fail independently of a guest metadata-only right; opening a special object can itself have effects, so arbitrary hostile directories need stronger admission |
| `O_CREAT \| O_EXCL` | Same-filesystem name creation arbitration at the native call | Cannot make guest handle publication and filesystem creation one transaction |
| `dup` | Separate descriptor close ownership while retaining one open description | Position and status flags remain shared; importing via `dup` does not isolate the embedder's offset or append flags [H05] |
| `pread`/`pwrite` | Explicit offsets independent of the description's current offset | A Windows open's shared position still needs one owner and serialization; append and concurrent truncation need their own contract [H06] |
| `O_APPEND` with one native `write` | Host appends at write time rather than at a stale previously measured EOF | Does not imply atomicity across multiple calls or unlimited transfer sizes; guest rights/share semantics and host `pwrite` interactions remain distinct [H04] |
| `ftruncate` | Changes the acquired object's length | Destructive effect persists on later publication failure; memory mappings are separate consumers and can change failure behavior [H07] |
| `flock`, `O_SHLOCK`, `O_EXLOCK` | Cooperative host locking of an open file description | Advisory locks do not enforce the Windows read/write/delete sharing lattice against native actors; Q08 tests this explicitly [H04], [H08] |
| `renameat` on one filesystem | Native replacement of one directory entry while open descriptors keep their object | No cross-volume transaction, guest delete-sharing check, Windows disposition behavior or crash-durability promise follows automatically [H09] |
| `unlinkat` | Remove a name while an open capability can continue to use the object | Native unlink visibility differs from classic Windows delete-pending semantics [H10] |
| `fsync`, optional Darwin `F_FULLFSYNC` | Explicit host synchronization requests | Successful writes/close are not durability guarantees; a returned sync success is not a power-loss test [H11], [H12] |

Q02 observes independent positions from independent opens and shared position
and append status for a duplicated open. Q04 records identity across hard links,
rename, replacement and unlink while retaining the original open. It then
recreates a name and observes the new object independently. This does **not**
establish that `(st_dev, st_ino)` can be persisted forever: once the old object and
its retained native references are gone, identifier reuse needs an incarnation
or fresh discovery. Filesystem/volume identity must be scoped to a live host
volume occurrence, not merely an integer from an old receipt.

Q06 performs a single-byte write at `2^32 + 17`, records the resulting length, and
truncates immediately to two bytes. The logical extent is just over 4 GiB; only
a few blocks need backing on the admitted sparse-capable host profiles. It also
isolates `RLIMIT_FSIZE=4` and ignored `SIGXFSZ` in a child: the first six-byte write
can transfer four bytes, and the next write fails. The parent observes the
retained four bytes. This exercises partial effects followed by a later native
failure; it does not reproduce a Windows disk-full result or prove behavior
under real storage faults. Signal-interrupted reads/writes, delayed device I/O
failure, and close failure remain explicit qualification gaps.

Q08 establishes an exclusive advisory lock before releasing a child through a
pipe. That independently opened native actor writes to the file while its
competing nonblocking lock request fails. The parent checks the content and child
exit. No sleeps choose the interleaving; bounded pipe readiness checks limit a
broken handshake. This directly tests the limit of the selected native advisory
mechanism. Cross-Forge-process mediation is not implemented by this fixture.

### Close ownership: pinned implementation inspection

The archived Darwin `close(2)` manual lists `EINTR` and `EIO` but does not alone
settle every ownership consequence of a failed close. [H13] In Apple's XNU
`xnu-12377.1.9`, pinned at
`f6217f891ac0bb64f3d375211650a4c1ff8ca1ea`,
[`fp_close_and_unlock`](https://github.com/apple-oss-distributions/xnu/blob/f6217f891ac0bb64f3d375211650a4c1ff8ca1ea/bsd/kern/kern_descrip.c)
detaches the descriptor from the process table before its final `fg_drop`.
The same file's `close_nocancel` also contains earlier descriptor/guard validation
paths. This is implementation evidence supporting a platform-specific close
ownership contract, not a blanket rule that every close error consumes ownership
or that current libc cancellation is resolved.

The probe transfers each descriptor into one RAII owner and never blindly
retries `close`. A production Darwin owner still needs a reviewed outcome table
for the exact admitted libc/kernel interface. This source was inspected to
answer that narrow ordering question only. The file carries APSL 2.0 and
historical notices; no source was copied or proposed for vendoring. The research
does not make a licensing suitability conclusion for future reuse.

## Reproduction

For an unretained Darwin development run, build the standalone probe with an
explicit compiler and SDK, then execute it with the selected existing temporary
parent directory. Use the capture driver for qualification receipts:

```sh
"$(xcrun -f clang++)" -isysroot "$(xcrun --sdk macosx --show-sdk-path)" \
  -std=c++20 -Wall -Wextra -Werror -Wconversion -O2 -g \
  docs/research/guest-filesystem-qualification/posix.cpp -o /tmp/fs1-posix
/tmp/fs1-posix /path/on/the/selected/volume
```

The optional positional parent overrides `FORGE_FS_PROBE_PARENT`, then `TMPDIR`,
then `/tmp`. Each run creates a fresh `forge-fs1-XXXXXX` directory, uses only owned
names beneath it, and removes it on normal and exception exits. Native resources
use scoped owners; child-only resource limits do not modify the parent.
Abnormal process termination can leave that uniquely named directory, which must
be reported and removed explicitly. Preserve a failing receipt rather than
rerunning over its output directory.

For a second Darwin case profile, use an isolated APFS case-sensitive disk image
or an existing approved test volume and pass its mount path. Record the actual
creation/attachment commands and `diskutil info` output with the capture. Do not
reformat an existing user volume. This package does not require broad disk access
or a new permanent production workflow.

The retained recipe uses an 8 GiB virtual sparse image, so Q06's large offset is
within its virtual capacity while the sparse write consumes only a few blocks.
Apple's archived APFS tool guide documents creating APFS disk images with
`hdiutil`; the actual filesystem personality, attachment and detach outcome
still require the capture log. The failed 128 MB request is preserved and is not
interpreted as a documented minimum-size rule. [H14]

## Sources

All links below were checked on 2026-12-07. Documentation is not a native
observation; archived pages are labeled by their authority and vintage. No
upstream implementation is imported.

| ID | Primary source | Use and limit |
| --- | --- | --- |
| H01 | [Apple: filesystem formats in Disk Utility](https://support.apple.com/guide/disk-utility/file-system-formats-dsku19ed921c/mac) | Named APFS variants; not a selected-volume observation |
| H02 | [Apple: Files and directories](https://developer.apple.com/documentation/technologyoverviews/files-and-directories) | Case variability and display-name versus filesystem-name distinction |
| H03 | [Apple: archived APFS FAQ](https://developer.apple.com/library/archive/documentation/FileManagement/Conceptual/APFS_Guide/FAQ/FAQ.html) | UTF-8, case/normalization preservation and early-version caveats; retired document |
| H04 | [Apple: archived open(2)](https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/open.2.html) | Native open flags, append, no-follow and advisory-lock mechanics; retained host must qualify its current behavior |
| H05 | [Apple: FileDescriptor.duplicate](https://developer.apple.com/documentation/system/filedescriptor/duplicate(as:retryoninterrupt:)) | Shared offset/status versus per-descriptor close-on-exec |
| H06 | [Apple: archived write(2)](https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/write.2.html) | Counts, positioned writes, offsets and failure categories |
| H07 | [Apple: archived truncate(2)](https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/truncate.2.html) | Size effects and write requirement; future mappings excluded |
| H08 | [Apple: archived flock(2)](https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/flock.2.html) | Cooperative scope, duplicate/fork relationship and nonblocking conflict |
| H09 | [Apple: archived rename(2)](https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/rename.2.html) | Same-filesystem name effects and failure categories |
| H10 | [Apple: archived unlink(2)](https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/unlink.2.html) | Name removal versus last retained open |
| H11 | [Apple: archived fsync(2)](https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/fsync.2.html) | Host/device synchronization distinction |
| H12 | [Apple WWDC19: Optimizing Storage in Your App](https://developer.apple.com/videos/play/wwdc2019/419/) | `fsync`, `F_FULLFSYNC`, ordering and cost; no power-loss qualification |
| H13 | [Apple: archived close(2)](https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/close.2.html) | Native errors and close ownership question |
| H14 | [Apple: archived APFS Tools and APIs](https://developer.apple.com/library/archive/documentation/FileManagement/Conceptual/APFS_Guide/ToolsandAPIs/ToolsandAPIs.html) | APFS `hdiutil` image mechanism; actual size/personality support and cleanup are separately observed |
| W01 | [Microsoft: Naming Files, Paths, and Namespaces](https://learn.microsoft.com/en-us/windows/win32/fileio/naming-a-file) | Guest namespace categories; host path helpers cannot replace guest parsing |
