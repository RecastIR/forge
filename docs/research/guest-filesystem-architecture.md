# Guest filesystem identity, namespace, sharing and synchronous files

**FS.1 — research and qualification; proposed architecture, no production API admission.**

The recommendation is a Windows-owned namespace and open/share model backed by
concrete Darwin file and directory capabilities. Start with synchronous regular
files in explicitly mapped, cooperatively controlled local directories. Separate
the file object from an open instance, a guest handle binding and a native
descriptor. Delay destructive effects on existing objects until the relevant
open has passed sharing admission. Exclusive creation has a separate pre-identity
reservation and committed-name boundary. A failed publication can release
internal ownership without
undoing a file that has already been created or truncated.

Windows x64 → macOS ARM64 is the only implementation target. Linux-guest and
Windows-x86 examples below test ownership boundaries; they propose no new target.
This report feeds **IO.2a architectural reconciliation**, then **IO.2b implementation
planning**. IO.1a's older milestone labels are historical inputs, not a competing
schedule. None of its proposed implementation slices is adopted by this report.

## 1. Baseline, evidence and questions answered

The audited baseline is
[`34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f`](https://github.com/RecastIR/forge/commit/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f).
IO.1a PR #61 is present through merge
`2f27727a35f56a1d9977e38c3af7a4a58bffe594`; its research recommendations remain
proposals. The [source audit](guest-filesystem-qualification/source-audit.md)
traces current ABI, checked guest memory, native descriptors, CRT streams,
registration and retirement and distinguishes compiler host-file use from guest
I/O. Its [hash manifest](guest-filesystem-qualification/source-audit.json) pins
that audit independently of experiment producer revisions.

Current guest I/O is bounded captured-standard-stream output. There is no general
path resolver, file handle table, sharing domain, CRT descriptor table or
file-backed memory implementation. A first synchronous implementation can reuse
the current managed run's lifetime pin and checked staging without introducing a
complete asynchronous engine. Independent process occurrences can nevertheless
run concurrently and may reach the same host file. [Source audit]

The [qualification package](guest-filesystem-qualification/README.md) owns exact
commands, producer/source hashes, environment receipts, failed runs, semantic
predicates and applicability results. Its Windows and Darwin observations are
**separate native profiles**, not differential assertions that their raw outputs
must match. The lifecycle model describes a candidate protocol only.

| Label | Meaning |
| --- | --- |
| **Documented contract** | A named Microsoft/Apple/POSIX contract, with scope in the [source inventory](guest-filesystem-qualification/upstream-sources.md). |
| **Source audit** | Behavior read at the Forge or upstream revision identified by the cited file. Test source describes assertions, not a rerun. |
| **Native observation** | A retained successful native capture at its recorded OS, CPU, filesystem and configuration; limits remain attached. |
| **Model result** | An executable result for explicitly modeled states and schedules, independent of native API execution. |
| **Architectural inference / proposed** | A recommendation derived from stated contracts and assumptions, awaiting IO.2a. |
| **Unverified assumption** | An explicit implementation or host gate. Compilation, source identity and an ordinary CI pass do not discharge it. |

IO.1b has no result in the audited tree. Its separately inspected research branch
at [`a7b8dd72aa5e9e0f787724b67ce576fcf2bd82f6`](https://github.com/RecastIR/forge/blob/a7b8dd72aa5e9e0f787724b67ce576fcf2bd82f6/docs/research/guest-io-execution-architecture.md)
proposes a compatible synchronous subset, staged/native buffer distinctions and
separate effect/publication settlement. It retains the current public terminal
cleanup boundary and requires copyback to the original admitted MEM incarnation.
Its model and Darwin mechanism receipts were available; its Windows ledger at
that revision retained a failed closure-predicate run. Those observations concern
its pipe/event/operation profiles, not FS.1 regular-file qualification. Section 12
records interface assumptions without promoting or editing that parallel work.

## 2. Semantic identity and ownership

These are distinctions in meaning, not a demand for eight production classes.
Unless noted, this section is **proposed**. Microsoft's duplicated-file-position
contract makes the open-instance distinction observable. File IDs require volume
scope and are not guaranteed unique over time. [W02], [W03], [W04]

| Identity/state | Owner; equality and validity | Retained dependencies; observable state | Retirement |
| --- | --- | --- | --- |
| Guest namespace context | One Windows process occurrence; immutable policy/domain reference plus its drive/current-directory snapshot. Equal spelling in two contexts need not resolve equally. | Root directory capabilities, drive map, current drive and per-drive directories; interpretation profile. | Process admission cutoff stops new resolutions; admitted resolutions retain snapshots/capabilities until settlement. |
| Guest path spelling | Request-owned bounded UTF-16 sequence and namespace classification. Equality of spelling is only textual. | Original spelling and lossless parsed components; no native pointer into guest memory. | Request settlement. Never a permanent file-identity key. |
| Directory entry | Namespace domain; parent directory incarnation + name under the chosen comparison + binding generation. | Parent capability and observed target identity. Name visibility, original spelling and replacement generation. | Rename/unlink/replacement invalidates the binding, not the retained target. Native external changes make an unvalidated cache stale. |
| Filesystem object | Shared filesystem compatibility domain; mounted-volume occurrence + native object identity while pinned + Forge incarnation. Hard links and repeated mappings can name the same object. | At least one native identity-preserving capability while share/operation state requires it; type and applicable share/delete relationships. | Remove the native-key association before the final pin is dropped. A later same native number gets a new internal incarnation. No eternal inode cache. |
| Open instance | Windows file-resource owner; a new successful open creates a distinct instance. Duplication preserves the instance. | Object identity, native owner, admitted access/share categories, synchronous position, mode, live entries, pending acquisitions and admitted operations. | Family-specific semantic cleanup after relevant live/publication obligations end; final native destruction after remaining operations/storage pins finish. |
| Guest handle entry | One process table; process identity + slot incarnation, independent of integer representation. | One live reference to the open; granted rights and per-handle attributes. Lookup retains identity and authority before dropping exclusion. | Consuming close removes that binding once. Close protection/invalid input do not consume it. Stale internal lookups cannot bind a replacement slot. |
| Native descriptor/capability | Concrete Darwin RAII owner; fd number meaningful only inside its owner's validity interval. Duplication creates another native close obligation, often sharing native open state. | Kernel open description and target object; actual native access. Root capabilities retain directories. | Exactly one platform-defined disposal; unpublished acquisitions are owned too. Native errors cannot justify closing a potentially reused number again. |
| MEM backing and views | Core AddressSpace/backing owner, not the file table. MEM identities are distinct from filesystem/open IDs. | Future file-storage relationship, file offset, view permissions and coherence contract; retaining storage alone grants no guest memory access. | Views/access authority retire through MEM; backing can outlive a file handle. File truncation, mapped deletion and dirty writeback need a separate consumer contract. |

### 2.1 Required alias and incarnation cases

| Case | Required result in this model |
| --- | --- |
| Two independent opens | Same filesystem object/share domain; separate open instances, position and native acquisitions. Never deduplicate opens solely to save descriptors. |
| Two duplicated handles | Separate handle grants/attributes and close membership; same open position and one original sharing obligation. A reduced-right duplicate must not reduce that open's original share categories. |
| Two hard-link names | Separate directory bindings, same pinned object identity/share obligations. Deleting one binding need not remove the other. |
| Rename while open | Existing open remains bound to its capability; path spelling changes no object/position identity. The namespace binding changes. |
| Replace a name | A newly resolved binding can name object B while an existing open still accesses A. Never reopen a path to finish an operation already admitted against A. |
| Delete then recreate | New binding generation and new object incarnation; do not infer continuity from the same string. |
| Native identifier reused | A released registry key cannot identify an old operation. Object IDs exist only with a retained native pin; a new unpinned lifetime is a new incarnation even if dev/inode repeat. |
| Same host object through two mappings | Within one compatibility domain, native identity converges to the same share object regardless of drive/root alias. Different domains are explicitly separate cooperative actors, not accidentally claimed global enforcement. |

### 2.2 Host identity recommendation

Use `fstat` on the **acquired** regular-file capability. A dev/inode pair is a
lookup aid inside a retained mount/volume occurrence, not a durable universal ID.
The domain holds its mount/root capabilities and keeps an object capability pinned
while that registry identity has observable obligations. A generation field such
as Darwin `st_gen` may strengthen a qualified profile; do not assume it is always
available, nonzero or suitable as a standalone resurrection test. Host rename and
hard-link relationships are characterized in FS-Q04. [P01], [P02]

For every operation, the retained open is authoritative after acquisition. A path
cache can accelerate discovery but cannot authorize data access. If native
identity stability is not established for a filesystem (remote IDs, synthetic
filesystems, removable-volume transitions), exclude it or provide a separately
qualified identity mechanism. Exposing a Windows volume/file ID also needs a
guest-volume policy: two guest drive aliases of one volume should not accidentally
invent two unrelated objects. Initial APIs need not expose `FileIdInfo` merely
because the internal registry needs identity.

## 3. Namespace and path profile

### 3.1 Bounded guest input

**Proposed:** `CreateFileW` is the primary ABI. Read little-endian 16-bit code units
through MEM checked copies, including overflow checks for `VA + 2*i`, and copy
into request-owned storage before native work. The first profile caps the
ordinary DOS path at 259 non-NUL UTF-16 code units plus terminator; separately
check native component-byte and depth limits. This is an explicit profile bound,
not a claim that all Windows paths have that limit. [W05], [W06]

A missing terminator within that bound is a classified overlength error. An
inaccessible or overflowing guest range follows the existing guest-fault channel;
it is not silently converted to host EFAULT or an invented Windows errno. Decode
surrogate pairs for validation; reject malformed UTF-16 rather than replace
characters. Windows can store names outside a Unicode-scalar-only policy; this
proposal does not claim fidelity for such names. First admission is ASCII only,
so valid non-ASCII input is deliberately unsupported. Preserve original name
spelling; do not normalize Unicode, transliterate, strip accents or lowercase the
stored name. ANSI entry points are deferred until a code-page/locale owner and
loss policy are specified.

### 3.2 Path capability matrix

The reference corpus is [path-corpus.json](guest-filesystem-qualification/path-corpus.json).
The capability/case evidence and qualification gaps are in
[host-paths.md](guest-filesystem-qualification/host-paths.md). Windows namespace
recognition occurs **before** DOS component processing. [W05], [W06]

| Category | Semantic owner and interpretation | First-profile admission / later gate |
| --- | --- | --- |
| `C:\dir\file` | Windows context maps a drive to an explicit root capability; no host drive inference. | Admit mapped drive-absolute ordinary DOS paths. Unmapped drive fails deliberately. |
| `\dir\file`, `dir\file`, `C:file` | Respectively current-drive root, process current directory, per-drive current directory. `C:file` is not `C:\file`. | Recognize and reject as unsupported initially. Context design reserves independent process current/per-drive state; later relative-path APIs require atomic snapshot/change semantics. |
| Separators / `.` / `..` | For ordinary DOS paths, accept slash/backslash as separators, remove `.` and resolve `..` at the guest component level, clamped at mapped guest root. | No host `realpath` preprocessing. Collapsed component traversal still uses retained directories. Reject trailing separators, empty final file components and repeated internal separators; the final root or a path ending in dot/parent is not admitted as a regular-file name. |
| Component alphabet | Printable ASCII excluding Windows reserved delimiters; case-insensitive ASCII comparison, preserved original spelling. | No control/NUL bytes, `<>:"\|?*` within components; slash/backslash delimit. Every traversed directory rejects names outside the admitted alphabet, including non-ASCII host entries; no host Unicode comparison is trusted to resolve them. |
| Trailing dot/space; reserved device names | Ordinary Win32 interpretation differs from literal extended names. Device names can be special even with an extension. | Recognize and reject, including case variants of CON/PRN/AUX/NUL/COM1–9/LPT1–9 and device spelling variants. Do not silently trim and open a different ordinary file. Detailed additional reserved forms remain a corpus gate. |
| Case and Unicode | Windows profile owns equality, host supplies only measured capabilities. | ASCII case-insensitivity only. Reject any directory whose candidate names collide under admitted comparison. Non-ASCII/Unicode equivalence, per-directory NTFS case-sensitive mode and full Windows upcase behavior are later gates. |
| Extended `\\?\`, device `\\.\`, NT-native forms | Prefixes change namespace interpretation and cannot simply be stripped. | Recognize before normalization, return explicit unsupported outcome. Extended paths are not a workaround for profile limits. |
| UNC / remote | Namespace router distinguishes `\\server\share` and extended UNC before local resolution. | NET handoff later. No fallback to a local absolute host path. |
| Symlink/junction/reparse | Traversal can change target/root and race with replacement. | Reject traversed symlinks and other reparse-like indirection; Darwin no-follow and directory capability traversal are mechanisms, not Windows reparse fidelity. |
| Streams / short names | `name:stream` and DOS short-name aliases have independent interpretation/identity consequences. | Reject colon outside the drive prefix and do not synthesize 8.3 aliases; later qualification must relate stream identity and share state. |
| Directory / device / pipe target | Namespace parsing is not object-type admission. | Parent directories are traversal capabilities only. Final target must be regular; guest directory handles, devices, FIFOs, sockets and pipes return deliberate unsupported/type outcomes. |

### 3.3 Host capability and policy ownership

Name the reference profile **Windows x64, local NTFS, ordinary Win32 wide paths,
default case-insensitive directories**. Record actual OS build, filesystem flags,
volume identity, component limits and probe results; the name alone does not prove
those properties. The initial host profile is **Darwin ARM64, local APFS,
case-insensitive volume**, with the admitted ASCII directory policy. APFS can
also be case-sensitive; case-sensitive results must be recorded as a separate
profile. Neither profile guarantees NTFS Unicode equivalence. [A01]

The retained native evidence now includes Windows 10.0.20348/x64/local NTFS,
macOS 26.7.2/ARM64/default case-insensitive APFS, and a separately mounted
case-sensitive APFS sparse image on the same Darwin profile. Both APFS volumes
merged the tested composed/decomposed Unicode spellings, while this NTFS
reference distinguished them. The image admitted distinct ASCII case variants.
Exact configuration and limits are in the [retained results](guest-filesystem-qualification/README.md#retained-results).
These are native capability observations; admitting a Windows-compatible
resolver on APFS-CS still requires its own implementation qualification.

The embedder/composition owns explicit root mappings, host access policy and the
shared compatibility-domain lifetime. Each Windows process occurrence owns its
own current-directory/per-drive state. A future directory change snapshots a new
context for that occurrence; admitted operations retain their old snapshot.
Native `chdir` is unnecessary and prohibited by this recommendation because two
occurrences can execute independently.

Resolve relative to directory capabilities, inspecting each component under the
admitted comparison rule, using `openat` with no-follow/directory flags where
appropriate and inspecting the final acquired fd. Existing casing is preserved.
On case-sensitive APFS, an ASCII-insensitive lookup adapter must enumerate a
parent internally, detect zero/one/multiple matches, then open the exact retained
spelling; creation must share that parent-name admission exclusion. Do not pick
the first directory entry or force lowercase names. Guest directory enumeration
need not be implemented to support this internal traversal. [P01]

No persistent name cache is required initially. Cooperative rename/create/remove
invalidates the affected directory generation. Native external directory mutation
can invalidate it without notification; mtime checks or filesystem events do not
make lookup and use atomic. The first profile therefore requires mapped writable
directories to be cooperatively controlled. External mutation is detected where
possible and may force a retry/failure; a complete coherence guarantee against
unrelated writers is **not admitted**.

**Compatibility and confinement are separate.** A root mapping plus no-follow
prevents some path surprises but does not prove a sandbox: hard links can point
to storage also named outside a root, retained directories can be moved, mount
transitions matter, and opening a special device can itself have effects before
`fstat` rejects it. The first contract trusts the configured local directory
population and actor policy. Strong hostile-actor confinement needs separate
capability/policy qualification. In particular, no scan-then-open claim defeats
an uncooperative replacement race.

## 4. Access, sharing and open effects

### 4.1 Access is four separate questions

1. **Requested guest rights:** exact Win32 desired access after supported generic
   expansion; reject unrecognized rights/flags before effects.
2. **Granted handle rights:** checked on every operation and on duplication;
   possession of a native fd with broader access must not grant more guest rights.
3. **Native acquisition rights:** enough for the selected host mechanism, subject
   to host policy/permissions; host POSIX permission bits are not Windows ACLs.
4. **Share categories:** data read/execute, data write/append, and delete are the
   categories compared across participating opens, not the full access mask.

Metadata-only access (`dwDesiredAccess == 0`, attributes/EA) is a distinct case.
Do not convert it to a data-read share category because the host adapter happens
to use `O_RDONLY`. Nor should an empty-category open with share zero become an
exclusive data open. FS-Q03 records the relevant native cases; the MS-FSA sharing algorithm
explicitly limits both participating opens to nonempty data/delete categories.
That filesystem algorithm informs, rather than replaces, the Win32 qualification.
[W23], [W01], [W07] and
the pinned Wine inspection inform the boundary. A concrete metadata-only Darwin
capability without unwanted read permission (for example a qualified `O_EVTONLY`
route) is a gate before admitting it. Initial production slicing can reject zero
desired access while retaining this distinction in the architecture.

### 4.2 Open-disposition and effect ledger

The table's Windows disposition behavior is **documented**; the host sequencing is
**proposed** for ordinary writable regular files without special attributes or
ACL/template changes. Success last-error values are interpreted only in the two
documented disposition cases below. Other success error slots are not evidence.
[W01], [W08]

| Disposition | Absent / present | Initial requested access | Candidate native sequence after policy validation | Success status / committed effect |
| --- | --- | --- | --- | --- |
| CREATE_NEW | Create / fail existing | GENERIC_WRITE or READ\|WRITE | Reserve parent-name intent; `openat(O_CREAT\|O_EXCL,...)`; discover/pin object; admit object share claim; publish. Never overwrite existing. | New empty binding; existing returns ERROR_FILE_EXISTS. No success last-error assertion. |
| OPEN_EXISTING | Fail absent / open | GENERIC_READ, GENERIC_WRITE or both | Noncreating, nontruncating native acquisition; `fstat`, object/share admission, publish. | Existing bytes/size preserved. Missing leaf vs missing parent distinguished. |
| OPEN_ALWAYS | Create / open | GENERIC_WRITE or READ\|WRITE for creation; READ existing can be an extension gate | Existing-open attempt; on absence exclusive create; on existence race bounded restart under cooperative name exclusion. | Existing: ERROR_ALREADY_EXISTS; new: zero. Retain which native branch actually committed. |
| CREATE_ALWAYS | Create / truncate | GENERIC_WRITE or READ\|WRITE | Existing nontruncating acquisition, identity/share admission, then `ftruncate(0)`; absent path exclusive create. | Existing: ERROR_ALREADY_EXISTS; new: zero. Truncation changes the existing object, preserving its hard-link identity. |
| TRUNCATE_EXISTING | Fail absent / truncate | GENERIC_WRITE or READ\|WRITE | Existing nontruncating acquisition, identity/share admission, then `ftruncate(0)`. | No new binding; size zero after success. No success last-error assertion. |

For every row, accept only supported sharing bits (R/W/D) and exactly `dwFlagsAndAttributes == FILE_ATTRIBUTE_NORMAL` in the first
slice; zero or any other flag/attribute combination remains unadmitted until
separately qualified. Initially require null security/template inputs,
noninheritance and no delete-on-close, OVERLAPPED, NO_BUFFERING, WRITE_THROUGH,
BACKUP_SEMANTICS, POSIX_SEMANTICS or unknown flags. Attribute support begins with
normal files; hidden/system/read-only and creation-attribute persistence require
explicit metadata policy before being accepted. Do not pretend that ignoring
attributes is compatible. Some valid Windows combinations outside this bounded
table deliberately remain unsupported.

Append-only access belongs to the write share category but is not ordinary
random-write authority. `lseek(END);write` cannot establish atomic append among
independent opens. Native `O_APPEND` can place each native write at EOF; chunking
one guest request into several native writes can expose interleaving. The first
slice defers append-only opens until rights, final cursor semantics, per-call
atomicity expectations and permitted actors have a qualified contract. [W09], [P03]

### 4.3 Sharing is bidirectional and has a domain

For admitted nonempty data/delete categories, require for every live independent
open `e`: `access(new) ⊆ share(e)` **and** `access(e) ⊆ share(new)`. This equation
uses normalized R/W/D categories, not native flags or raw GENERIC bits. Pure
metadata opens are a separate contract, not a naïve application of its second
test. Sharing belongs to the **open instance** and survives closing one of its
duplicates. An access-reduced duplicate neither creates a new independent open
nor weakens the original sharing obligation. [W01], [W02], [W08]

| Actor | Recommended mechanism / guarantee | Limit |
| --- | --- | --- |
| Same guest process | Windows table + domain object/share admission for ordinary opens; duplicates reference one open. | Stale values must not re-resolve to a new entry during an admitted operation. Unqualified imported regular files require the identity-overlap exclusion in section 6.2. |
| Another guest occurrence in the same host composition | Explicit shared filesystem domain; object identity converges across drive/root aliases. Domain lifetime outlives every attached process/acquisition. | A per-process registry alone is insufficient. Existing Forge runtime instances are per-occurrence; sharing the domain is a new composition input, not existing behavior. |
| Another Forge host process | No initial guarantee. Possible later broker or cooperative IPC/lock-file protocol with crash recovery and same namespace/identity interpretation. | A C++ mutex or process-local map cannot coordinate it; advisory locking alone does not encode the complete R/W/D matrix. |
| Unrelated native process | Native access/permissions remain whatever the host enforces. Probe open/write/unlink behavior explicitly. | Ordinary Darwin advisory locks cannot force Windows sharing or classic delete-pending visibility on an uncooperative process. Excluded from fidelity claim. |

Native `flock`, byte-range locks and Darwin atomic open-lock flags can assist a
cooperative protocol, but do not provide Windows access/share/delete semantics.
FS-Q08 deliberately contrasts Windows kernel-enforced cross-process sharing with
a native actor opening/writing despite another POSIX actor's advisory lock. A
broker broadens cooperating scope, not kernel enforcement against all programs.
[P04], [U01]

## 5. Admission, publication, failure and retirement

This protocol is an **architectural recommendation**. It separates physical
blocking work from logical exclusion. It is not a production lock hierarchy.

### 5.1 Candidate sequence

1. Check the invocation/process gate and supported scalar inputs. Copy/bound the
   path through MEM; preflight required guest result storage and reserve
   internal publication capacity. There is no native effect yet.
2. Snapshot the namespace context. Resolve to retained directory capabilities.
   Admit a parent-name intent for a create/replace/destructive-name operation;
   release the short directory-registry mutex before native work. Every
   participating open, including nondestructive OPEN_EXISTING, must honor an
   active parent-name intent before using a newly visible binding; otherwise it
   could bypass the creator's still-pending object/share admission. Before an
   exclusive native create, also register an unidentified-creation reservation
   in the shared domain; opaque regular-file imports must honor this reservation
   because their descriptors need not carry a usable parent/name provenance.
3. For an existing file, acquire a native capability **without O_TRUNC**, then
   inspect type and identity from it. An unopened path stat is not authoritative.
   For absent creation, `O_CREAT|O_EXCL` atomically wins a new binding but already
   commits an external creation effect before its new identity is known.
4. Join or create the pinned object-incarnation record and compare all relevant
   open/share reservations under short object metadata exclusion. Install a
   pending open/share claim before releasing that exclusion. An incompatible
   existing open rejects before truncation; release the unpublished capability.
   For successful fresh-create admission, atomically replace the unidentified
   reservation with the pinned object's pending claim under the same admission
   synchronization used by import overlap checking and publication.
5. Validate the retained name/object relationship required by this API while its
   logical intent remains active. Perform the selected effect on the **retained
   descriptor**. For an existing destructive open this is `ftruncate`, never
   a second pathname open with `O_TRUNC`. Settle actual native result/effect.
6. Commit a preallocated guest handle only if target process admission and the
   pending publication token still permit it. Commit installs live ownership
   before consuming pending authority. A target cutoff rejects publication.
7. Consume the token exactly once on every commit/abort path. Release pending
   share/name claims and private native ownership as appropriate; retain the
   effect ledger. Cleanup cannot resurrect handles or erase external effects.

Name intent keys use pinned parent-directory identity plus the guest comparison
key, so drive aliases and case variants cannot bypass them. They are scoped to
participating actors and the relevant binding; object
share claims converge by pinned native identity, so hard-link aliases cannot bypass
the check. Creating/linking/renaming a fresh binding through another alias before
its creator registers sharing is outside this model; future participating link/
rename operations must honor the same provisional-object publication rule. A conflicting participant can wait/retry outside metadata locks or
receive the chosen bounded failure. Do not block a global domain/process lock
while waiting for that intent. Lock-order and progress details require IO.2a.

### 5.2 Race/effect ledger

| Race or failure | Required settlement |
| --- | --- |
| Share conflict on existing destructive open | Nondestructive acquisition can be closed; no truncate/create/namespace effect is permitted before the share verdict. Native access/open side effects such as atime are separately characterized, not a claimed zero-effect sandbox transaction. |
| Name replaced during lookup | Capability still identifies its acquired object; compare the required binding under the cooperative intent. If the name no longer names it, abort/retry before destructive work. A later read through a published open remains on its original object. |
| Uncooperative replacement after final check | No userspace recheck closes this race against arbitrary native actors. Initial profile excludes such namespace mutation; broader mediation/confinement is a gate. Do not claim a post-effect check can undo the wrong truncate. |
| Identity known only after native open | Native owner exists privately before semantic admission. Hold it while identifying/checking the object. Do not publish first or count a path as identity. |
| Opaque import races a fresh create before identity registration | Import publication waits/retries while any unidentified-creation reservation exists. Atomically replace that reservation with the object claim, or settle native work and committed effects before releasing it on abort. Retirement revokes publication but cannot remove the exclusion while creation can still complete. This protocol is an architectural prerequisite outside the current model. |
| Fresh create then internal/share/publication failure | The exclusive creation may remain visible. Release fd/claims; record created-object identity and failure stage. Do not unlink by path as a universal rollback: it may now name another object, and a committed create was observable. |
| Successful truncate then handle install failure | Original data is already lost. Close unpublished ownership and record `truncated=true`; never claim rollback from descriptor close. Reserve capacity ahead of effects to eliminate routine avoidable late allocation failures. |
| Native error after some effect | Capture errno immediately; record committed count/size/name observations separately from return status. Native failure does not imply unchanged state. |
| Target retires during acquisition | Pending token either pins the semantic share state required to commit while gate is open, or loses to target cutoff and aborts. No guest result delivery after terminal admission ends. Already executed external effects survive. |
| Duplicate loses its last source handle while pending | Reservation keeps the open's relevant semantic state until commit/abort, or retirement invalidates publication coherently. A storage-only reference cannot authorize a new entry. |
| Unpublished owner abandoned | A move-only/local scope owner consumes the remaining native and publication obligations once without a guest callback. Final native destruction may wait for admitted native users. |

The published result is not the linearization point for every effect. Open/share
admission, namespace creation, truncation and guest handle installation have
separate observable commitments. Windows syscall-internal fault/resource-failure
ordering is not fully specified by a simple API page. Native fixtures qualify
selected defined failures; Forge-injected publication failures are **model
results** and implementation obligations, not invented native observations.

### 5.3 IO-I15 applied to filesystem state

Track live bindings, pending publication, admitted operations, retained storage,
semantic share/deletion cleanup and final destruction separately. The model's
candidate keeps a share claim while live bindings or admitted publication
reservations remain; an operation can retain a native owner after semantic
cleanup without authorizing fresh opens/duplicates. IO.1b must determine whether
a given operation-close contract needs a longer semantic obligation. The model commits its native write before all close/completion/retirement
permutations; only completion/storage retention overlaps cleanup. It does not
qualify releasing sharing before a native effect has committed. This candidate
is not a claim about racing Windows `CloseHandle` and I/O.

Current synchronous managed execution does not require terminal cancellation
of an in-progress service: external close returns BUSY. Preserve that restriction
for the first consumer. Future retirement first stops acquisition/guest-delivery
admission, settles or rejects pending publications, detaches handles and drains
remaining native obligations under IO.1b/EXEC. Native cleanup remains callable
after guest execution is prohibited. A refcount alone cannot implement this order.

## 6. Minimal synchronous operation contract

**Proposed first mechanism:** one explicit 64-bit position per ordinary open
instance, serialized per open; use `pread`/`pwrite` on its private native capability
for random-position transfers. Independent opens have independent cursors;
duplicates share the same cursor and serialization. This avoids two competing
authorities (native offset and a cached guest cursor). Native `read`/`write` with
one open description is also credible if that becomes the sole cursor authority;
it must still serialize a guest operation's chunks and seek/truncate sequence.
Neither choice imposes a host-wide file lock. [W10], [P03]

| Operation / boundary | Guest-observable proposal and native work | Gate or limit |
| --- | --- | --- |
| Read, positive length | Validate read right, writable guest output/count through MEM; native `pread` into bounded owned staging; copy successful bytes through current MEM authority for the original admitted memory binding; update shared cursor by actual committed count. | Null OVERLAPPED synchronous only. Short transfer/EOF must not read uninitialized staging. No pointer into guest memory spans blocking work; section 6.2 defines the binding-stability prerequisite. |
| EOF / short read | Distinguish ordinary synchronous EOF from overlapped EOF and pipes. For the selected regular-file NULL-OVERLAPPED profile, characterize success with zero count at EOF and successful prefix at end. | Only native Windows fixture results and the correct API subcase qualify the exact return; no generic ERROR_HANDLE_EOF rule. [W11] |
| Write, positive length | Validate write right and buffers; copy guest input before each bounded native chunk; account every positive return exactly once; update cursor for effects even if a later stage fails. | Failure to publish count does not undo bytes. The first profile excludes concurrent mutation of the admitted input/binding, including by an embedder; single-thread guest execution alone does not establish that restriction. Broader snapshot/alias semantics belong to MEM/IO.1b. [W09] |
| Zero length | Validate handle/right and required scalar outputs, report count zero; do not dereference an unused data pointer or truncate/extend/advance position. | Apply the selected regular-file contract; a pipe/remote null operation can differ. [W09], [W11] |
| Seek | Require GENERIC_READ or GENERIC_WRITE; decode Win32 signed relative displacements and unsigned FILE_BEGIN interpretation explicitly; checked arithmetic; verify host `off_t` representability before changing cursor. Seek beyond EOF need not grow file. | Initial domain is 0…INT64_MAX and the actual host native limit; values above it deliberately fail. Test >4 GiB independently of guest pointer width. [W12] |
| Size | Require FILE_READ_ATTRIBUTES/equivalent or the qualified containing-directory permission rule, then retained capability `fstat` and checked 64-bit conversion; no cursor mutation. | Exact 32-bit split-return APIs are separate ABI consumers. Metadata observation can race with another admitted writer. [W13] |
| SetEndOfFile | Snapshot the current cursor under per-open serialization and apply native `ftruncate` to that size; preserve that open's cursor and other opens' independent cursors. | Needs write grant. Extension-byte expectations are not invented: Microsoft leaves extended contents undefined for this API. Mapped-file restrictions need MEM reconciliation. [W14] |
| Append | Dedicated append permission/mode; native O_APPEND considered; object-level mediation may be needed for one guest operation across chunks. | Deferred from first slice. No claim that read+seek+write is atomic append or that an entire multi-sector write is atomic. |
| Flush | Require GENERIC_WRITE; file-data flush is distinct from a successful write/close. Evaluate Darwin `fsync` and `F_FULLFSYNC`, preserving actual failure. | Recommend `F_FULLFSYNC` for the strict local durable-flush profile when supported; no silent downgrade. Return/error and device-support qualification required; no crash-durability claim from a normal run. [W15], [A02] |
| Close | Validate live binding/family and protect-from-close attributes (no invented read/write/delete grant), consume one binding, trigger semantic cleanup at its chosen boundary, release final native owner when safe. | Darwin close error/ownership must be settled by its platform contract; never unconditionally retry EINTR on a possibly reused fd. No blanket close-as-flush promise. [W16], [P05] |

### 6.1 Transfer errors and output publication

Native `-1/EINTR` retry is valid only when the call reports no transferred bytes
and the specific native operation permits retry. A positive short result has
already committed that prefix, even when a later call fails. Never restart the
whole request. Capture errno before cleanup/logging, keep guest last error
thread-owned, and do not infer meaning from success errno. Zero native progress
on a nonempty write must not spin indefinitely. [P03]

Preflight count and data ranges before effects. Bounded read staging owns native
output while blocked. If later guest-memory delivery fails, report the existing
tagged guest fault and retain the native effect/cursor record; do not manufacture a
successful Windows return. Overlapping data/count output ranges need a defined MEM/IO.1b ordering or an
explicit profile rejection before effects; preflight alone does not settle alias
semantics. Whether a Win32 partial-error count is defined is
API/subcase-specific; the internal committed-byte ledger remains precise even
when no guest output value is promised. The native Darwin limit fixture
characterizes partial effects; it does not establish Windows disk-full parity.

Proposed error families (exact mapping requires the relevant fixture):

| Condition | Windows-facing policy / effect |
| --- | --- |
| Missing leaf / missing intermediate parent | ERROR_FILE_NOT_FOUND / ERROR_PATH_NOT_FOUND, distinguished during retained traversal. |
| Existing CREATE_NEW target | ERROR_FILE_EXISTS; preserve contents. |
| Guest sharing conflict | ERROR_SHARING_VIOLATION, before destructive work. Native EACCES is not automatically sharing. |
| Permission/read-only host policy | ERROR_ACCESS_DENIED, subject to API/attribute-specific qualification. |
| Invalid/stale/wrong-family handle | ERROR_INVALID_HANDLE; no path fallback or fd reinterpretation. |
| Unsupported namespace/object/flag | Deliberate ERROR_NOT_SUPPORTED or existing tagged unsupported channel selected by service admission; IO.2a must choose one consistent API policy. No successful emulation by omission. |
| Negative seek / overflow / native-width limit | Qualified ERROR_NEGATIVE_SEEK or ERROR_INVALID_PARAMETER for the selected case; reject before cursor/effect changes. |
| ENOSPC / EDQUOT / EFBIG | Record count/effects, translate according to the file-write profile (current output maps them to ERROR_DISK_FULL). Keep host configuration/signal faults distinct. |
| Allocation/publication exhaustion | No fabricated success. Pre-effect exhaustion has no file effect; late exhaustion records any already committed creation/truncation. |
| Unknown native failure | Preserve native diagnostic and fail explicitly; do not silently return zero bytes as EOF. |

### 6.2 Imported descriptors and synchronous IO/MEM/EXEC boundary

Captured standard descriptors are a distinct import contract. `dup` shares offset
and status flags with the embedder; it isolates close ownership, not file state.
Do not switch an imported description to O_APPEND/O_NONBLOCK or initialize an
independent explicit cursor and claim isolation. Existing captured-stream tests
and signal policy remain authoritative until a reviewed migration. [Source audit],
[P06]

Native access flags cannot reconstruct an imported descriptor's Windows desired
access, share mask or guest open-instance relationship. Therefore the first slice
must exclude identity overlap between unqualified imported regular-file streams
and ordinary opens in the shared filesystem domain. Enforce this in both
directions: an ordinary acquisition rejects an existing import overlap before
existing-object destructive effects; capture/import for a newly attached
occurrence rejects live or pending ordinary-open overlap before publication.
Fresh exclusive creation has the distinct pre-identity effect boundary in
section 5.1: an opaque import may privately capture/inspect its descriptor, but
must wait/retry before guest publication while any unidentified creation exists.
The creator installs its object claim before atomically removing that exclusion,
or settles the acquisition and external effects before releasing it on abort.
Retirement cannot drop the reservation while native creation can still complete;
keeping the exclusion authorizes settlement, not renewed publication. This
conservative rule can delay unrelated imports. Bounded retry or quiescent import
admission is sufficient for the proposed first slice; progress policy belongs to
IO.2a, and waits occur outside metadata/process locks. A narrower provenance
mechanism would have to join the creator's retained reservation and ordering;
a supplied path or asserted share mask alone is insufficient. This protocol has
not been exercised by the bounded model.

Track the exclusion by pinned
volume/object incarnation across aliases and occurrences. Release it only after
the import's live references, pending publication and admitted native-use
obligations settle; a storage-only pin need not retain it. A path or fd-number
comparison is insufficient. Rejection is an unsupported-profile/composition
admission result selected by IO.2a, not a fabricated ERROR_SHARING_VIOLATION for
a Windows share mask that was never known.

This is a proposed admission prerequisite, not behavior already implemented by
`StandardHandles`. An explicit import contract declaring grant, sharing,
open-instance identity and transfer ownership could replace that restriction
after IO.2a review. Never infer an all-share or exclusive-share mask from
O_ACCMODE. Any original native descriptor retained by the embedder is still an
external actor outside the Windows-sharing promise.

A synchronous ordinary-file operation needs: a validated handle incarnation and
grant; retained open/native owner; the active invocation and permission to block;
bounded host staging; MEM-checked input/output transfers; exact count/error/effect
settlement; and native disposal independent of guest callbacks. For the current
profile, per-open serialization can span a blocking native call, while table,
domain registry, process and MEM locks cannot. An operation must not wait for a
guest callback while holding that per-open lock. IO.1b chooses future cancellation
and terminal-drain policy; this slice needs no completion queue or worker pool.

Before admitting this synchronous slice, verify that the selected managed and
embedding caller contract excludes conflicting allocation/view/backing mutation
for the entire service call. If it does not, consume a MEM-issued identity-bound
operation capability and revalidate the original binding and current permission
at copyback. Rechecking that the same numeric VA is writable can target a new
allocation and is insufficient. A RUNNING process pin retains the process; it
does not retain a guest memory binding or authorize native access. Staging keeps
native operands safe while blocked but does not discharge this copyback gate.
The same rule applies to scalar count outputs and chunked write input snapshots.

Native cleanup must finish before the existing public EXITED/FAULTED terminal
publication. Transferring future native work to isolated retirement ownership
would require an explicit EXEC/RTP/embedding contract change; the modeled
publication cutoff is not permission to make that change implicitly. These are
the precise synchronous interfaces carried forward from the separately inspected
IO.1b draft, not a requirement for a general asynchronous execution engine.

## 7. Deletion, rename, metadata and future consumers

### 7.1 Deletion is not a refcount synonym

**Documented distinction:** DELETE access authorizes a deletion operation;
FILE_SHARE_DELETE permits compatible other opens; disposition/delete-on-close
records intent; name visibility and retained data lifetime are different again.
Explicit classic `FileDispositionInfo`/delete-pending and optional POSIX
disposition are separate contracts. Extended POSIX disposition changes
link-removal/reopen timing. `DeleteFileW` supplies no caller mode selector; its
actual behavior must be tied to the selected OS/filesystem profile rather than
automatically labeled classic. [W17], [W18], [W26]

The second Windows capture completed execution but failed the initial predicate:
on build 20348/NTFS, `DeleteFileW` left old duplicated data access usable while
reopening the name failed with ERROR_FILE_NOT_FOUND, not the assumed
ERROR_ACCESS_DENIED. The corrected fixture keeps that API-default observation
separate from an explicit `FileDispositionInfo` control and tests CREATE_NEW
while the old duplicate remains live. This characterizes name reuse versus
retained object lifetime without asserting which internal flags the API used.
The failed capture remains a failed receipt; corrected profile outcomes are
identified separately in the qualification inventory.

**Proposed:** keep object/open deletion state separate from a directory binding's
visibility. A duplicate belongs to the same open; closing one cannot trigger its
last-handle effect prematurely. Independent opens contribute their own sharing
and closing relationships. A deletion of one hard-link name must not blindly
remove every alias. Process retirement closes that process's bindings, not
another occurrence's references. Pending publications obey the same IO-I15 order.

Classic Windows deletion cannot be faithfully implemented by an immediate bare
POSIX `unlink`: visibility and later opens can differ. Holding a hidden renamed
file is not a universal solution either: it commits namespace changes and must
handle crashes, aliases, external actors and name reuse. The recommendation is to
**defer guest deletion/rename APIs and DELETE/DELETE_ON_CLOSE admission initially**,
while preserving the state distinctions and FILE_SHARE_DELETE bit in the open
contract. Native delete/rename probes settle identity/lifetime boundaries; they
do not make a deferred guest API supported.

Before classic deletion is admitted, choose exact Windows API and filesystem
profile, qualify duplicates/independent opens/hard links/delete-pending reopen,
reserve the affected name/object relationship, and specify what semantic cleanup
must retain. Before optional POSIX disposition is admitted, qualify its own
visibility timing and extended flags separately. Mapped/image sections introduce
additional restrictions and cannot be approximated by holding an fd longer.

### 7.2 Rename and replacement

Within a supported local native volume, a `renameat` operation is a candidate
atomic name replacement mechanism. Its successful namespace effect does not
replace preexisting retained opens; those continue on their original objects.
Windows access/share/delete and replacement rules must be checked before that
effect, for both source and destination identities. Reserve multiple names/objects
in a stable order and release broad metadata locks before the syscall. [W19], [P07]

Classic replacement must not inherit Darwin's open-target behavior merely because
all Windows handles specify FILE_SHARE_DELETE. The initial Windows NTFS capture
failed when the fixture assumed `MoveFileExW(MOVEFILE_REPLACE_EXISTING)` could
replace an open destination; it returned ERROR_ACCESS_DENIED. That failed run is
retained, not a completed FS-Q04 qualification. Microsoft separately defines
FILE_RENAME_POSIX_SEMANTICS to permit replacing a destination with existing handles
while those handles continue to address the replaced file. The corrected probe
distinguishes classic open-target rejection, rename through a retained open, and
replacement after the relevant handles close. Optional extended rename behavior
remains documented and unexecuted. [W24], [W25]

Same-volume native atomic name change is not a multi-step transaction with handle
publication or metadata adaptation. Cross-volume `MoveFileEx` copy/delete behavior
has different failure/effect semantics; it is excluded. After any ambiguous native
failure, record observed effect and identities. Never restore/delete a pathname
without proving it still names the owned binding, and do not promise rollback for
already visible replacement. Crash consistency is a separate gate.

### 7.3 Minimum metadata and enumeration boundary

| Data / consumer | Initial requirement | Kept separate or deferred |
| --- | --- | --- |
| Type | Acquired capability must be a regular file; directories are internal traversal objects. | Special-device and pipe protocols. |
| Size / identity | Native 64-bit size plus pinned volume/object association for admission. | Allocation size, valid-data length, exposed durable IDs, sparse policy. |
| Attributes | Admit normal-file subset and reject unsupported creation attributes explicitly. | Windows HIDDEN/SYSTEM/ARCHIVE/READONLY persistence is not POSIX mode-bit equivalence. Full ACL/security descriptor behavior is separate from both. |
| Timestamps | No timestamp/resolution observation is retained by FS.1; range-check any future FILETIME conversion (100 ns since Windows epoch). | Precision, rounding, unsupported birth time, delayed update and extreme-date policy require API fixtures. Never synthesize precision from a finer integer unit. [W20] |
| Enumeration | Future search resource owns a retained directory capability, pattern interpretation and continuation state; close family may differ from ordinary handles. | Mutation semantics, wildcard/8.3 behavior, ordering and EOF/errors need named APIs. No promise of stable order or snapshot from native readdir. [W21] |

Directory enumeration is a later guest consumer, not an FS.1 completion
prerequisite. A private traversal scan does not commit a future FindFirst/FindNext
contract. Enumeration state must not keep a process invocable after retirement.

## 8. Lifecycle and synchronization invariants

| ID | Invariant / failure prevented |
| --- | --- |
| FS-I01 | A retained handle lookup names its original binding/open incarnation. A path binding is revalidated for name operations; replacement never silently redirects an admitted data operation. |
| FS-I02 | Every native acquisition and pending publication has one owner and settles once; failed construction and abandonment are included. |
| FS-I03 | Publication requires live process gate plus valid acquisition authority. Storage retention cannot revive semantically retired state (IO-I15). |
| FS-I04 | Independent opens retain independent cursor/share claims; duplicates share an open and cannot prematurely clean it up. |
| FS-I05 | Object identity/share arbitration spans aliases and participating occurrences in the explicitly shared domain. Native-number reuse creates no continuity without a pin. |
| FS-I06 | Sharing is admitted before destructive existing-file effects; a pending claim prevents another participant from passing an incompatible check while native work runs. |
| FS-I07 | Already committed create/truncate/write/rename effects survive internal failure settlement. Internal release is not an external rollback certificate. |
| FS-I08 | MEM owns guest access; no native file-resource reference authorizes a stale VA, writable output view or future guest delivery. |
| FS-I09 | Semantic cleanup and final destruction are separate; final native disposal works after guest callback/continuation admission has ended. |
| FS-I10 | No domain registry, handle-table, process or MEM mutex spans blocking native work or guest execution. Per-open sequencing is narrow and has a defined non-callback progress rule. |
| FS-I11 | Host status/error and guest status/error are captured and classified independently; unspecified outputs never become assertions. |
| FS-I12 | Namespace equality, access rights, Windows sharing/disposition, guest error mapping and CRT state remain guest/provider-owned; native capabilities do not embed those policies. |

FS-I01 protects admitted identity and authority; it does not promise that raw
Windows handle integers never recycle. General handle decoding, sentinels,
reuse and exhaustion must be qualified before the ordinary-handle consumer,
following IO.1a IO-I05/IO-I14 and IO-V02. Every admitted lookup binds its actual
entry incarnation before native use; it must not later re-resolve a stale integer.
The model's generation example tests that retained-identity rule only.

Proposed ordering: process/table admission is short; obtain object/directory
references before unlocking; acquire multiple domain intent keys in a stable
domain/object/name order; acquire per-open serialization only after registry
locks are released. Never acquire MEM/process locks while holding a domain mutex
across a callout. Use short MEM copies outside domain exclusion. If another
consumer needs a reverse order, it must restructure admission or return retry,
not silently introduce a cycle. Logical reservations may span native blocking
work without holding their registry mutex, but still need abandonment and
bounded-progress policy. FS-Q07 models ordering, not liveness of kernel calls.

Blocking sites include path traversal/open, metadata fetch, native read/write,
flush, close, advisory lock acquisition and waiting for conflicting reservations.
"Local regular file" does not imply a bounded completion time. Current RUNNING
pins avoid unsafe concurrent destruction but do not promise cancellable I/O.
IO.1b/EXEC must set terminal progress guarantees before changing that restriction.

## 9. Candidate comparison and reuse tests

| Candidate | Coverage / ownership / effects | Coordination and common-path cost | Recommendation |
| --- | --- | --- | --- |
| Direct Darwin calls + small adapters | Native capability owns storage and often offset; can implement basic bytes/size. Pure pathname wrappers miss two-way sharing, name incarnations and classic delete behavior. O_TRUNC before share check is unsafe. | Low state overhead; host permissions/advisory controls only; no Windows inter-occurrence enforcement. | Useful concrete mechanism, insufficient full design. |
| Windows-owned namespace/open/share state + native capabilities | Separate namespace binding, pinned object, open and entry; staged acquisition, explicit effect ledger and native ownership. Small regular-file profile can avoid async machinery. | One handle lookup/right check, per-open sequencing, short domain arbitration on open/close; native transfer plus checked staging. No measured zero-overhead claim. In-process cooperative scope only. | **Primary recommendation.** Add only state needed by the first file consumer; keep it behind existing compatibility/platform boundaries. |
| Broker / extensive mediation | Can coordinate multiple Forge host processes and centralize namespace/disposition state. Must specify crash recovery, IPC admission, leases, effect commit and client retirement. | IPC/state/policy cost, startup/deployment complexity; unrelated native actors still bypass a userspace broker. | Defer until a concrete cross-process or stronger fidelity requirement justifies it. |

Broader Unicode fidelity may also require a guest-owned name catalogue with
encoded physical names when the native filesystem merges names that the chosen
Windows profile distinguishes. That is an architectural option, not a qualified
design: it introduces metadata transactions, crash recovery, host-name visibility
and external-actor policy. Simple string normalization cannot preserve distinctions
that it discards. The ASCII-only first profile avoids requiring that mediation
before an ordinary-file consumer exists.

The pinned [Wine 10.0 inspection](guest-filesystem-qualification/upstream-sources.md#upstream-implementation-inspection)
answers one precise question: its server separates inode-wide share checks from
native fd acquisition and delays truncation until after sharing. It also has
mapping and metadata-only exceptions, illustrating why the elementary equation
is bounded. This is implementation evidence, not Windows authority, and importing
Wine's server is not recommended. No upstream source is copied; potential reuse
would need per-file LGPL review and independent qualification. [U01]

| Design check | What can be reused | What must stay guest/profile-owned |
| --- | --- | --- |
| Hypothetical Linux guest | Move-only native owner, retained directory capability, pinned object identity, one-shot acquisition settlement, effect ledger, MEM/EXEC access boundaries. | Byte-oriented pathname rules, cwd/fd tables, unlink visibility, open flags/permissions, errno, open-description sharing, dup/close semantics. Linux is not Windows share masks with different names. |
| Hypothetical Windows x86 guest | File/open/object semantic identities and 64-bit file offsets; native ownership and domain protocols. | 32-bit handles/pointers, structure alignment, split words, calling convention and marshaling; do not narrow offsets with pointers. Current bit-63 standard values cannot define a universal HANDLE representation. |

Common concrete ownership helpers are justified by current captured descriptors
and future opened files. A universal virtual filesystem, common guest access-mask
enum, generic callback cleanup hook or mandatory object hierarchy is not justified
by these two design checks. Measure concrete lookup/staging cost with the first
consumer before specializing further.

## 10. Evidence design and limits

| Family | Bounded native/model question | Qualification boundary |
| --- | --- | --- |
| FS-Q01 | Existing/absent dispositions, existing-file conflict preservation, safe native open then truncate. | Native failures observed; publication-allocation failures belong to model/injection, not claimed Windows syscall instrumentation. |
| FS-Q02 | Separate-open and duplicate offsets; access/ownership after one close. | Selected synchronous operations only; no concurrent same-handle-close undefined behavior test. |
| FS-Q03 | Both share directions, close/duplicate transitions, metadata-only exceptions. | Windows native sharing versus modeled cooperative domain; Darwin has no equivalent native mask. |
| FS-Q04 | Hard links, rename/replacement, retained identity, deletion/recreation. | Identity equality/inequality relations, not fixed inode values or a guarantee to force native reuse. |
| FS-Q05 | Case collision, Unicode lookup, original names, filesystem/volume configuration. | Native observation does not broaden the deliberately ASCII-only proposed profile. |
| FS-Q06 | Zero/EOF/short read, cursor, append, >4 GiB, truncation/flush; native partial effects where controllable. | Windows/Darwin matrices differ; concurrency append, close-error ownership and power-loss durability stay gates. |
| FS-Q07 | Publication vs source close/target retirement, pending authority, effects surviving failure, stale identity. | Deterministic executable model; no production or native race certification. |
| FS-Q08 | Cross-process native Windows share exclusion and advisory POSIX bypass. | Participating domain / another Forge process / unrelated native actor are separate scopes. |

Receipts record actual raw fields, not fixture-authored expected-success summaries.
Validators check scenario-specific relations and counts as well as producer
hashes, typed raw/normalized consistency and environment. Negative controls mutate
meaningful facts together with normalization so a checksum mismatch alone cannot
pass as semantic validation. Legitimate nondeterministic IDs, times, filesystem
flags and unconstrained observations stay variable. Failed native builds/runs
remain recorded with their cause; corrected observations use new files/revisions.

The [qualification README](guest-filesystem-qualification/README.md) is the
authority for which environments actually ran. Source-level path-corpus proposals
are not an implemented resolver test. The model explores a deliberately small
state space; it does not prove absence of arbitrary scheduling bugs, lock cycles,
allocation failures or crashes. Ordinary Forge CI does not run these research
native fixtures unless the explicit capture recipe is installed for a capture.

FS.1a strengthens the evidence mechanism without changing the recommendations
or the production audit baseline. Its [review disposition](guest-filesystem-qualification/fs1a-review.md)
records the reproduced trace-swap, historical-inventory and command-contract
false passes. Historical model v1 captures retain only their original aggregate
ownership-transition scope. A separately registered model v2 capture observes
actual action bodies, stable process/binding/acquisition/operation identities,
admission cutoffs and delivery decisions. The authoritative capture ledger binds
all historical receipts, raw observations and setup logs; exact command contracts
are selected from each historical producer's Git bytes. None of this retroactively
adds observations to old receipts or closes a production integration gate.

## 11. Deferred capability ledger

| Gate | Deferred family and reason | Admission condition / preserved assumption |
| --- | --- | --- |
| FS-G01 | General Unicode/ANSI/relative paths and case-sensitive host admission; broader namespace fidelity. | Named Windows namespace/code-page/upcase policy, malformed-input fixtures, UTF-16/native representability, path-length rules, independent process cwd changes and qualified case/Unicode lookup and collision handling. APFS-CS native observations do not qualify the guest case adapter. No lossy identity transformation. |
| FS-G02 | Metadata-only/append/delete rights and non-normal attributes. | Separate requested/granted/native/share rights; measured host capabilities and exact native results; append chunk/cursor/actor policy; persisted attribute owner. |
| FS-G03 | Classic deletion, delete-on-close, extended POSIX disposition, rename/replacement. | API-specific visibility/reopen/duplicate/hard-link model, qualified name/effect ordering, same-volume policy, process-retirement tests and crash-recovery decision. |
| FS-G04 | Cross-host-process/uncooperative-actor guarantees. | Explicit coordination domain, protocol/security/crash recovery, mount/identity lifetime, sharing and namespace guarantees that can actually be enforced. Root mapping alone is insufficient. |
| FS-G05 | Directory enumeration and notifications. | Owning continuation, close family, wildcard/short-name rules, ordering/non-snapshot behavior, mutation/error semantics and terminal delivery policy. |
| FS-G06 | Byte-range locks/oplocks. | Selected Windows lock owner/duplicate/process rules, conflicts with memory mappings/I/O and host actor scope; oplock break notification requires IO.1b. |
| FS-G07 | Alternate streams/short names. | Stream vs object/share identity, name parsing and metadata/enumeration preservation; no new parallel identity authority. |
| FS-G08 | Sparse/advanced allocation, compression/encryption, full security descriptors. | Range/allocation semantics, permissions and privilege owner, native capability and failure effects; preserve distinction from file size and host mode. |
| FS-G09 | Reparse fidelity/confinement. | Link/junction traversal, namespace transitions, race-resistant access policy and special-file pre-open effects; Windows reparse and host symlink behavior are not equivalent. |
| FS-G10 | File mappings. | MEM-owned backing/views, truncation/EOF fault/coherence, shared writeback and mapped-image deletion/share interactions; file retention never grants VA access. |
| FS-G11 | UNC/remote filesystems. | NET routing, remote identity/reconnect, share/delete/lock behavior, cancellation and durability semantics; no accidental local fallback. |
| FS-G12 | Devices/pipes and async file I/O. | Resource-family operations, nonseekability, native close/cancel completion and buffer authority from IO.1b/CONC/EXEC. |
| FS-G13 | Native close errors, partial-failure mapping and durable flush. | Darwin ownership on interrupted/failed close; exact guest output/error contracts; injected late native/internal failures; flush-support/failure checks without false power-loss proof. |
| FS-G14 | Production publication/lifetime implementation. | Failure sweep, preserved effect ledger, deterministic alias/retirement schedules, descriptor leak/ownership instrumentation and IO-I15 consumer qualification. Passing FS.1 model does not close it. |
| FS-G15 | Imported regular-file overlap and generalized descriptor adoption. | Enforce the initial two-way identity-overlap exclusion, including the pre-identity creation/import reservation, or qualify explicit imported grant/share/open-instance/transfer semantics. Native access flags never supply missing Windows sharing provenance. |

## 12. Explicit handoffs

| Track | Required FS.1 input and unresolved interface |
| --- | --- |
| IO.1a/resource | Ordinary file entry vs open vs filesystem object; rights/attributes; same-open duplication; one-shot pending publication; semantic cleanup distinct from storage destruction. Standard selection must not become a second owner; qualify import overlap exclusion or explicit import sharing provenance. |
| IO.1b | Synchronous operations retain validated open/native authority and owned staging, may block, settle count/error/effect once and cannot deliver through retired MEM/EXEC authority. Bind copyback to the original admitted memory incarnation; coordinate chunk and aliased-output semantics. Decide later cancel/drain/callback policy without requiring full async for synchronous files. |
| MEM | File-object/storage identity is not backing/view identity. Verify caller-serialized binding stability for the whole synchronous call, or supply an identity-bound operation/revalidation capability. Future mapping consumer owns alias/coherence/truncate/writeback/permissions; no file owner grants guest VA access. |
| EXEC | Windows context follows process occurrence; shared domain lifetime follows composition. Existing RUNNING pin/close refusal and cleanup-before-public-terminal-result remain. Target publication/guest delivery cutoff and mandatory callback-free cleanup must compose; isolated deferred native retirement needs explicit contract review. |
| CONC | Independent occurrences already need shared-domain coordination. Define table/object/directory/per-open order and reservation progress; no broad lock across blocking native work. Cross-process scope requires separate design. |
| RTP | A provider descriptor owns/borrows a Windows handle according to selected CRT API; FILE* owns provider buffering/layout. `_open_osfhandle`, `_fdopen`, duplicate and failure transfers require selected legacy-MSVCRT/UCRT qualification; preserve one authoritative close obligation. [W22] |
| NET | Recognize remote prefixes and defer deliberately; remote namespace/identity/share/durability are not forced into local APFS assumptions. |
| IO.2a | Reconcile profile, domain ownership, metadata/append/deletion gates, publication/cleanup order, error channel, cursor mechanism and close/durability policy. |
| IO.2b | Plan independently verifiable ordinary-handle/native-owner/namespace/open/share/transfer slices after decisions, with concrete regression/failure-injection gates. Do not treat this report's slice as an accepted implementation task. |

## Sources

The [upstream inventory](guest-filesystem-qualification/upstream-sources.md)
records contract URLs, source revisions, applicability and reuse/license limits.
The detailed [Windows notes](guest-filesystem-qualification/windows-reference.md)
and [host/path notes](guest-filesystem-qualification/host-paths.md) supplement the
fixture evidence without becoming parallel architecture specifications.

[Source audit]: guest-filesystem-qualification/source-audit.md
[W01]: https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-createfilew
[W02]: https://learn.microsoft.com/en-us/windows/win32/api/handleapi/nf-handleapi-duplicatehandle
[W03]: https://learn.microsoft.com/en-us/windows/win32/api/winbase/ns-winbase-file_id_info
[W04]: https://learn.microsoft.com/en-us/windows/win32/api/fileapi/ns-fileapi-by_handle_file_information
[W05]: https://learn.microsoft.com/en-us/windows/win32/fileio/naming-a-file
[W06]: https://learn.microsoft.com/en-us/windows/win32/fileio/maximum-file-path-limitation
[W07]: https://learn.microsoft.com/en-us/windows/win32/fileio/file-security-and-access-rights
[W08]: https://learn.microsoft.com/en-us/windows/win32/fileio/creating-and-opening-files
[W09]: https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-writefile
[W10]: https://learn.microsoft.com/en-us/windows/win32/fileio/file-pointers
[W11]: https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-readfile
[W12]: https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-setfilepointerex
[W13]: https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-getfilesizeex
[W14]: https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-setendoffile
[W15]: https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-flushfilebuffers
[W16]: https://learn.microsoft.com/en-us/windows/win32/api/handleapi/nf-handleapi-closehandle
[W17]: https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-deletefilew
[W18]: https://learn.microsoft.com/en-us/openspecs/windows_protocols/ms-fscc/2e860264-018a-47b3-8555-565a13b35a45
[W19]: https://learn.microsoft.com/en-us/windows/win32/api/winbase/nf-winbase-movefileexw
[W20]: https://learn.microsoft.com/en-us/windows/win32/sysinfo/file-times
[W21]: https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-findfirstfilew
[W22]: ../runtime-provider-architecture.md
[W23]: https://learn.microsoft.com/en-us/openspecs/windows_protocols/ms-fsa/8c0e3f4f-0729-49f4-a14d-7f7add593819
[W24]: https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/ntifs/ns-ntifs-_file_rename_information
[W25]: https://learn.microsoft.com/en-us/openspecs/windows_protocols/ms-fsa/87f86c9b-6c2a-4803-84b7-131a74a434fa
[W26]: https://learn.microsoft.com/en-us/windows/win32/api/winbase/ns-winbase-file_disposition_info
[A01]: https://support.apple.com/guide/disk-utility/file-system-formats-dsku19ed921c/mac
[A02]: https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/fsync.2.html
[P01]: https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/open.2.html
[P02]: https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/stat.2.html
[P03]: https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/write.2.html
[P04]: https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/flock.2.html
[P05]: https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/close.2.html
[P06]: https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/dup.2.html
[P07]: https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/rename.2.html
[U01]: https://github.com/wine-mirror/wine/blob/b073859675060c9211fcbccfd90e4e87520dc2c2/server/fd.c

## 13. Recommended first filesystem profile

**Proposed:** Windows x64 ordinary `CreateFileW`-style synchronous regular files,
mapped local drive-absolute directories, ASCII case-insensitive lookup with
original spelling retained, a qualified case-insensitive local APFS host and named
NTFS reference. Case-sensitive APFS remains a separate host-admission gate despite
its now-retained native capability evidence.
Only the bounded access/disposition/flag matrix in section 4 is eligible. Require
cooperative control of mapped writable namespace and explicit sharing of one
filesystem domain among participating occurrences. Exclude identity overlap with
unqualified imported regular-file streams in that domain. Metadata-only/append/delete
rights, deletion/rename APIs, relative/extended/remote paths, non-ASCII names,
reparse points, guest enumeration, mappings and async operations remain gated.
This profile is deliberately narrower than general Windows file compatibility.

## 14. Recommended architecture and assumptions

Keep Windows semantics in compatibility state: process namespace context, typed
handle bindings, open instances with shared duplicate position, and a shared
object/share domain. Darwin owns concrete native capabilities and native results;
MEM/EXEC own access and execution authority. Use nontruncating acquisition before
existing-object share admission, pending publication authority before effects,
and an explicit effect ledger. Pin native identity while registry obligations
exist; never use a path or unqualified fd/inode as permanent identity. Assumptions
are named local-filesystem identity stability, controlled namespace actors and
the existing synchronous managed admission restriction. IO.2a must accept or
change these assumptions explicitly.

## 15. Candidate first synchronous implementation slice

After IO.2a/IO.2b, implement one ordinary-file family with owned native open/close,
type/rights validation, mapped absolute-path resolution, the section 4 bounded
dispositions, two-way sharing across attached occurrences, `ReadFile`, `WriteFile`,
`SetFilePointerEx`, `GetFileSizeEx`, `SetEndOfFile`, qualified `FlushFileBuffers`
and `CloseHandle`. A same-process same-access duplication consumer is a useful
separate commit once IO-I15 publication/close tests pass; do not generalize it
into cross-process duplication/inheritance. If a smaller first cut is needed,
admit only OPEN_EXISTING and CREATE_NEW, then gate OPEN_ALWAYS/truncating opens
on the same reviewed admission/effect protocol. Error mapping, destructive
publication failure and native-close ownership must be tested before admitting
the corresponding API, not left to an unobservable destructor. Prerequisites
also include two-way imported-object exclusion through unidentified creation,
and MEM authority tied to the original admitted buffer binding or a verified
whole-call no-mutation precondition. Preserve cleanup before current public
terminal results. This is planning input, not production implementation approval.

## 16. Qualification gaps and deferred capability gates

The selected Windows/NTFS and both Darwin/APFS case profiles have successful
native receipts, with normal and instrumented default-volume Darwin execution.
The case-sensitive evidence is for the named sparse-image profile. Native
fixtures characterize the gap; the model qualifies its bounded protocol only.
Outstanding production gates include real handle-table integration,
allocation/native-failure injection, namespace mutation/alias races, exact partial
error/count publication, native close-error ownership, durable-flush policy,
metadata-only access and append atomicity. Import admission during unidentified
creation and original-binding MEM copyback remain unmodeled integration gates.
Wider Unicode, external actors,
deletion/mappings, relative paths, devices and remote filesystems keep the named
FS-G01–FS-G15 gates. Linux portability runs do not qualify Darwin; no normal flush
test proves persistence across power loss.

## 17. Decisions requiring IO.2a reconciliation

1. Accept the bounded ASCII/mapped-drive/cooperative-actor profile or fund the
   additional namespace/Unicode/external-actor mechanisms it excludes.
2. Select the composition API and lifetime of the shared filesystem domain;
   define membership across process occurrences and repeated drive/root aliases,
   plus unqualified-import exclusion or explicit imported sharing provenance.
3. Choose pending-acquisition/semantic-cleanup ordering and its synchronization
   contract, including how long sharing survives admitted operations/target cutoff
   and how unidentified creation orders import publication without broad locks.
4. Select explicit cursor with positioned I/O versus native open-description
   cursor; preserve imported-descriptor behavior and define append separately.
5. Set API-specific unsupported/error/fault outputs, late-effect failure behavior,
   native-close ownership and strict/best-effort durability policies.
6. Reconcile IO.1b blocking/buffer/settlement requirements with current synchronous
   EXEC/MEM authority, original-binding copyback and cleanup before public terminal
   results, then give IO.2b an implementation sequence with consumer qualification
   gates. Do not make a full async engine a prerequisite.
