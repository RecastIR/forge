# IO.2a filesystem and networking dispositions

**Status: recommended dispositions, pending maintainer acceptance.** This is a
source-to-decision inventory. The [canonical guest I/O architecture](../../guest-io-architecture.md)
owns the proposed contracts; this inventory neither declares production support
nor replaces the historical investigations.

Inspected reconciliation baseline: `d506ded76d20c8575bbf78373a9eb147659e0770`.
FS source: [FS.1/FS.1a at reviewed revision](https://github.com/RecastIR/forge/blob/71fa3ac0694c0d2ecc54efdaeffe43dc25eb42d6/docs/research/guest-filesystem-architecture.md),
including its [review disposition](../guest-filesystem-qualification/fs1a-review.md).
NET source: [NET.1/NET.1a at reviewed revision](https://github.com/RecastIR/forge/blob/2acfa54b2b2b97edf7746152d05b5ee338d04590/docs/research/guest-networking-architecture.md),
including its [review disposition](../guest-networking-qualification/net1a-review.md).
Their production audits remain respectively `34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f`
and `20b0d8d984ec8a35e253c034d59194d252bf93bb`. Those identities are not rebased.

`Adopt` accepts the direction; `Refine` supplies composition or a narrower initial
profile; `Consolidate` places duplicate requirements under one canonical owner;
`Defer` retains a named later consumer; `Reject` excludes the proposed mechanism;
`External dependency` keeps another track authoritative; `Requires maintainer
decision` identifies a material acceptance choice. None means a production gate
has passed. All gates below remain open for the corresponding production consumer
unless the row explicitly identifies a historical evidence-only obligation.

## Filesystem proposals

FS.1 has no FS-D register. The reconciliation-local FS-P identifiers below index
its unnumbered proposals using exact section and table subjects. They are inventory
keys, not a second architecture decision namespace. Source: [FS architecture](../guest-filesystem-architecture.md).

| Item / source location | Disposition | Recommended selection and canonical owner | Remaining obligation |
| --- | --- | --- | --- |
| FS-P01 — §2, guest namespace context | Refine | Occurrence owns its Windows namespace snapshot; composition explicitly owns/shares the filesystem domain and root capabilities. [Ownership](../../guest-io-architecture.md#ownership) | Attach/retire and cross-occurrence domain membership qualification; no host-global current directory. |
| FS-P02 — §2, guest path spelling | Adopt | Bound and snapshot UTF-16 input into request-owned storage; spelling is not object identity. [Filesystem](../../guest-io-architecture.md#filesystem) | Input extent, malformed UTF-16 and fault-before-effect tests. |
| FS-P03 — §2, directory entry | Adopt | Parent incarnation, comparison key and binding generation identify a name relationship. Retained targets survive name replacement. [Filesystem](../../guest-io-architecture.md#filesystem) | Cooperative replacement/mutation validation; no authoritative persistent name cache initially. |
| FS-P04 — §2/§2.2, filesystem object | Adopt | Domain owns pinned volume/object association plus internal incarnation; derive identity from acquired capability, never a prior path stat. [Filesystem](../../guest-io-architecture.md#filesystem) | Remove registry association before last native identity pin; mount/ID-reuse tests. |
| FS-P05 — §2/§2.1, open instance | Adopt | Independent opens have independent position/share/native ownership; duplicates retain the same open and original sharing categories. [Filesystem](../../guest-io-architecture.md#filesystem) | Same-open reduced-right duplication cannot weaken original share obligations. |
| FS-P06 — §2, guest handle entry | Consolidate | Windows HANDLE binding owns a live reference and grant/attributes; retained lookup binds the original incarnation before unlock. [Representations](../../guest-io-architecture.md#representations) | Ordinary namespace, rights, sentinels, reuse/exhaustion and close-consumption qualification. |
| FS-P07 — §2, native descriptor | Consolidate | Concrete host owner settles exactly one disposal; fd is never guest identity. [Acquisition and retirement](../../guest-io-architecture.md#acquisition-and-retirement) | Host-specific close/error ownership, including interrupted close; no blind retry of a reused integer. |
| FS-P08 — §2, MEM backing/views | External dependency | MEM owns future file backing/view identity, access, coherence and destruction. [Memory authority](../../guest-io-architecture.md#memory-authority) | FS-G10; retained file storage grants no mapping authority. |
| FS-P09 — §2.1, hard links/rename/replacement/recreation | Adopt | Name equality and object continuity are distinct; converge hard-link and drive aliases by pinned identity, never reopen a path for an admitted data operation. [Filesystem](../../guest-io-architecture.md#filesystem) | Name-changing guest APIs remain deferred; identity/alias observations do not qualify them. |
| FS-P10 — §2.2, native identity strength | Refine | Use acquired `fstat` identity inside retained volume lifetime; optional `st_gen` is supporting evidence, not a universal resurrection test. [Filesystem](../../guest-io-architecture.md#filesystem) | Exclude unsupported remote/removable identity profiles; public durable file IDs are separate. |
| FS-P11 — §3.1, bounded wide input | Adopt | Initial ordinary path: at most 259 non-NUL UTF-16 code units plus terminator; overflow-safe checked reads, explicit malformed/overlength outcomes. [Filesystem](../../guest-io-architecture.md#filesystem) | ASCII is a milestone restriction, not a permanent Unicode architecture. Native component/depth bounds also apply. |
| FS-P12 — §3.2, drive-absolute/relative path classes | Refine | Admit only explicitly mapped drive-absolute DOS paths; recognize and reject root-relative, relative and drive-relative forms. [Filesystem](../../guest-io-architecture.md#filesystem) | Future cwd/per-drive changes are occurrence-owned snapshots; native `chdir` is rejected. |
| FS-P13 — §3.2, separators/dot/parent | Adopt | Parse ordinary separators and dot/parent components in guest namespace, clamp at guest root, then traverse retained capabilities. Reject repeated internal separators and unsupported trailing/final forms. [Filesystem](../../guest-io-architecture.md#filesystem) | Corpus qualification; native `realpath` does not replace guest parsing. |
| FS-P14 — §3.2, ASCII/case/spelling | Adopt | Printable admitted ASCII, preserved spelling and guest ASCII-insensitive equality; reject nonadmitted host names and ambiguous directory collisions. [Filesystem](../../guest-io-architecture.md#filesystem) | Full upcase/Unicode and APFS-CS adapter remain FS-G01; native Unicode observations cannot broaden admission. |
| FS-P15 — §3.2, reserved/special namespaces | Adopt | Recognize before normalization; reject reserved device names, trailing dots/spaces, extended/device/NT prefixes, UNC, streams and short-name synthesis initially. [Filesystem](../../guest-io-architecture.md#filesystem) | Every excluded class remains explicit unsupported behavior, never a fallback host pathname. |
| FS-P16 — §3.2/§3.3, traversal/type | Adopt | Native directory capabilities and no-follow traversal; final target must be regular. No guest directory/device/pipe/socket API follows from internal traversal. [Filesystem](../../guest-io-architecture.md#filesystem) | Trusted controlled directory population; special-file open effects and hostile replacement remain FS-G09. |
| FS-P17 — §3.3, initial host/reference profile | Refine | Initial local case-insensitive APFS host plus named NTFS reference; APFS-CS remains a separate admission gate even though its native behavior was measured. [Filesystem](../../guest-io-architecture.md#filesystem) | Qualify actual volume identity/case/limits; unsupported host profiles fail before use. |
| FS-P18 — §3.3, cooperative namespace and confinement | Adopt | Require controlled writable namespace actors; explicit mappings express compatibility/access policy, not a sandbox. [Providers and imports](../../guest-io-architecture.md#providers-and-imports) | FS-G04/09; hard links, moved directories and uncooperative mutations remain outside fidelity guarantees. |
| FS-P19 — §4.1, four access domains | Adopt | Requested rights, per-binding granted rights, native acquisition permissions and R/W/D share categories remain separate. [Filesystem](../../guest-io-architecture.md#filesystem) | Native O_ACCMODE cannot reconstruct Windows grants/shares; metadata-only is separately gated. |
| FS-P20 — §4.2, OPEN_EXISTING/CREATE_NEW | Refine | First useful consumer uses OPEN_EXISTING; add CREATE_NEW after the bounded ordinary read/write slice under the same acquisition/sharing contract and pre-identity reservation. [Filesystem](../../guest-io-architecture.md#filesystem) | CREATE_NEW cannot bypass existing sharing/import gates or claim rollback after name creation. |
| FS-P21 — §4.2, OPEN_ALWAYS/CREATE_ALWAYS/TRUNCATE_EXISTING | Defer | Keep nontruncating acquisition → identity/share admission → retained-descriptor effect sequence; initial production profile excludes these dispositions. [Filesystem](../../guest-io-architecture.md#filesystem) | Destructive/effect-failure tests and branch-specific success last-error contracts before admission. |
| FS-P22 — §4.2, access/flags/attributes | Refine | GR/GW/both for OPEN_EXISTING; GW or GR\|GW for CREATE_NEW; R/W/D share mask only; exactly FILE_ATTRIBUTE_NORMAL, null security/template and noninheritance. [Filesystem](../../guest-io-architecture.md#filesystem) | Zero/unknown flags, metadata-only, append/delete, OVERLAPPED and attribute persistence remain outside the first profile. |
| FS-P23 — §4.2, append | Defer | Preserve dedicated append right and per-call/actor semantics; `seek(END);write` is rejected as atomic append. [Filesystem](../../guest-io-architecture.md#filesystem) | FS-G02; chunking/O_APPEND cursor and interleaving qualification. |
| FS-P24 — §4.3, bidirectional sharing | Adopt | For relevant independent opens, require new access ⊆ existing share and existing access ⊆ new share. Duplicate handles retain one original open claim. [Filesystem](../../guest-io-architecture.md#filesystem) | Sharing is required with the first ordinary open; not postponed until a later feature. Empty metadata-category rules stay distinct. |
| FS-P25 — §4.3, actor domain | Refine | One explicitly shared in-host compatibility domain coordinates all attached participating occurrences/root aliases. Other host processes/native actors are outside Windows-wide enforcement. [Filesystem](../../guest-io-architecture.md#filesystem) | No advisory-lock or mutex claim substitutes for kernel sharing enforcement. FS-G04 remains open. |
| FS-P26 — §5.1, acquisition preparation | Consolidate | Validate invocation/profile/policy, snapshot path, reserve bounded publication capacity before native effects. [Acquisition and retirement](../../guest-io-architecture.md#acquisition-and-retirement) | Reservation failure is pre-effect; late faults retain actual effects. No heap operation object required. |
| FS-P27 — §5.1, parent-name intent | Refine | Domain logical intent uses pinned parent plus guest comparison key; every participating open honors it. Keep exclusion state, release its registry mutex before native work. [Synchronization](../../guest-io-architecture.md#synchronization-and-terminal-cleanup) | Bounded retry outside broad locks; alias/conflict/progress tests, including nondestructive opens during creation. |
| FS-P28 — §5.1/§6.2, unidentified creation/import | Refine | Before exclusive create, reserve unidentified creation; opaque import publication cannot pass until atomically replaced with pinned object claim or native acquisition/effects fully settle. [Providers and imports](../../guest-io-architecture.md#providers-and-imports) | FS-G15 is unmodeled production integration debt. Cutoff revokes publication but cannot prematurely erase the exclusion. |
| FS-P29 — §5.1, native existing acquisition | Adopt | Acquire existing file without creation/truncation, retain owner immediately, inspect acquired type/identity, then install pending object share claim. [Filesystem](../../guest-io-architecture.md#filesystem) | Share conflict occurs before any admitted destructive effect; acquired capability rather than path is authoritative. |
| FS-P30 — §5.1/§5.2, publish or abort | Consolidate | Commit installs live ownership under target/resource admission before consuming pending authority; abort consumes private owner/claims once. [Acquisition and retirement](../../guest-io-architecture.md#acquisition-and-retirement) | IO-I15, failed publication, target retirement, pending duplication/source-last-close and namespace exhaustion tests. |
| FS-P31 — §5.2, committed create/truncate/write | Consolidate | Scoped actual-effect record survives late failure; close does not undo creation or truncation, and path unlink is not universal rollback. [Errors and effects](../../guest-io-architecture.md#errors-and-effects) | Record identity, stage and committed extent; no persistent journal required for a synchronous call. |
| FS-P32 — §5.2, changed binding/external race | Refine | Revalidate required binding under cooperative intent before a name effect; retained data operations remain on the old object. [Filesystem](../../guest-io-architecture.md#filesystem) | Retry only before the operation's effect; post-effect checks cannot repair hostile replacement. |
| FS-P33 — §5.3, sharing versus retained operation | Refine | Distinguish live references, pending publications, admitted effects and storage. Initial synchronous operation retains the semantic claim needed for its uncommitted effects. [Acquisition and retirement](../../guest-io-architecture.md#acquisition-and-retirement) | FS model committed its write before close permutations; it does not justify releasing sharing before an admitted native effect. Future retained profile needs separate proof. |
| FS-P34 — §6, cursor choice | Refine | Select one explicit 64-bit cursor per newly owned ordinary open, serialized with positioned native I/O. Independent opens differ; duplicates share. [Filesystem](../../guest-io-architecture.md#filesystem) | No parallel native-offset cache; imported streams retain their existing native description semantics. |
| FS-P35 — §6, read/EOF/short/zero | Refine | Bounded staging, original-binding copyback, actual count/cursor progress and explicit EOF; zero length preserves position and does not dereference unused data. [Synchronous operations](../../guest-io-architecture.md#synchronous-operations) | API-specific required count storage, null OVERLAPPED and output ordering; no generic pipe/overlapped EOF policy. |
| FS-P36 — §6/§6.1, write/chunks/retry | Refine | Bounded input snapshots under chosen MEM A/B contract; actual positive progress counted once, never replayed after a later failure. [Memory authority](../../guest-io-architecture.md#memory-authority) | Snapshot timing/content stability, partial-error output validity and no-progress termination; EINTR retry only when no unreported effect. |
| FS-P37 — §6, seek/size/SetEndOfFile | Defer | Preserve explicit 64-bit cursor and retained-capability size; admit these only as follow-on consumers with exact rights and arithmetic. [Filesystem](../../guest-io-architecture.md#filesystem) | Signed displacement/unsigned FILE_BEGIN, >4 GiB, host off_t limits; SetEndOfFile and undefined extension contents need separate effect tests. |
| FS-P38 — §6, flush/durability | Defer | Qualified strict durable flush may use F_FULLFSYNC without silent fallback; ordinary write/close carries no durable-flush promise. [Filesystem](../../guest-io-architecture.md#filesystem) | FS-G13, support/error policy and device limits; normal execution cannot prove power-loss durability. |
| FS-P39 — §6, close | Refine | File-specific consuming close removes one valid unprotected binding, then semantic/native obligations settle; native close errors retain provenance. [Acquisition and retirement](../../guest-io-architecture.md#acquisition-and-retirement) | Exact native disposal and guest-error contract before first production close; no universal close-as-flush or retry rule. |
| FS-P40 — §6.1, errors/unsupported/faults | Consolidate | API-context native translation; MEM faults remain tagged faults; out-of-profile requests use the reconciled unsupported channel rather than invented Windows equivalence. [Errors and effects](../../guest-io-architecture.md#errors-and-effects) | Missing leaf/parent, access/share, seek, exhaustion and partial-write error rows need consumer predicates. |
| FS-P41 — §6.2, captured stream imports | Refine | Preserve duplicate-close ownership but shared native offset/status; do not impose ordinary-file cursor/mode policy. [Providers and imports](../../guest-io-architecture.md#providers-and-imports) | Bidirectional pinned-object overlap exclusion from ordinary opens; quiescent attach does not remove cross-occurrence ordering obligations. |
| FS-P42 — §6.2, synchronous stability/EXEC | External dependency | Current managed invocation keeps its execution pin and external-close BUSY contract; MEM A or B must independently authorize every deferred operand. [Memory authority](../../guest-io-architecture.md#memory-authority) | Whole-call embedding mutation/content exclusions must be verified; staging alone is insufficient. Preserve cleanup before public terminal result. |
| FS-P43 — §7.1, deletion/disposition | Defer | Distinguish DELETE rights, FILE_SHARE_DELETE, intent, name visibility and retained storage; defer guest deletion/delete-on-close and extended POSIX disposition. [Filesystem](../../guest-io-architecture.md#filesystem) | FS-G03; DeleteFileW observed behavior is separate from classic explicit disposition, not a blanket unlink rule. |
| FS-P44 — §7.2, rename/replacement | Defer | Retain original open identities; future same-volume rename needs source/destination share/name admission and stable multi-key ordering. [Filesystem](../../guest-io-architecture.md#filesystem) | Classic open-target rejection differs from optional POSIX rename; cross-volume copy/delete and crash rollback excluded. |
| FS-P45 — §7.3, metadata/enumeration | Defer | Only acquired regular-file type/identity needed initially. Future attributes/timestamps/enumeration have their own owners/continuations. [Filesystem](../../guest-io-architecture.md#filesystem) | No synthesized precision/attributes; internal traversal enumeration does not admit guest FindFirst/FindNext. |
| FS-P46 — §8, locking/progress | Refine | Short table/domain metadata scopes, retained logical reservations, narrow per-open sequencing, no broad lock across blocking work. [Synchronization](../../guest-io-architecture.md#synchronization-and-terminal-cleanup) | CONC lock/order and conflict progress qualification; local regular file/open/stat/close can block. |
| FS-P47 — §9, architectural alternatives | Refine | Select Windows namespace/open/share semantics plus concrete native capabilities; reject direct pathname wrappers as complete compatibility; defer broker/encoded-name catalogue. [Infrastructure](../../guest-io-architecture.md#infrastructure) | No new universal VFS, access-mask enum, class hierarchy or generic cleanup callback. |
| FS-P48 — §9, guest/host reuse | Consolidate | Reuse incarnation, ownership and acquisition mechanisms; guest rules and ABI stay specialized, native mechanism stays host-owned. [Extensibility](../../guest-io-architecture.md#extensibility-and-performance) | Linux FD/unlink rules and x86-32 representations are stress cases only; offsets never narrow with pointers. |
| FS-P49 — §§10/16, qualification limits | Adopt | Preserve native/model/production distinction, original failed receipts and FS.1a v1/v2 model limits. [Verification gates](../../guest-io-architecture.md#verification-gates) | Historical pass does not qualify real publication, memory mutation, import creation or concurrency. |
| FS-P50 — §§12–15/17, sequencing and six reconciliation questions | Consolidate | Canonical owner/profile, shared domain, acquisition order, cursor, error and MEM/EXEC selections replace competing candidate sequences; IO.2b derives the backlog later. [Infrastructure](../../guest-io-architecture.md#infrastructure) | Maintainer accepts the selected bounded architecture; no production implementation or full backlog in IO.2a. |

### Filesystem invariant dispositions

Each original row is retained individually. Source: FS.1 §8.

| Source invariant | Disposition | Canonical destination and preserved constraint |
| --- | --- | --- |
| FS-I01 | Consolidate | [Representations](../../guest-io-architecture.md#representations): bind original entry/open and retain name relationship separately; never retarget admitted I/O. |
| FS-I02 | Consolidate | [Acquisition and retirement](../../guest-io-architecture.md#acquisition-and-retirement): each native acquisition and pending publication settles once, including failed construction. |
| FS-I03 | Consolidate | [Acquisition and retirement](../../guest-io-architecture.md#acquisition-and-retirement): process/resource admission plus acquisition authority; storage does not resurrect publication. |
| FS-I04 | Adopt | [Filesystem](../../guest-io-architecture.md#filesystem): duplicate membership shares an open; independent opens retain independent cursor/share claims. |
| FS-I05 | Adopt | [Filesystem](../../guest-io-architecture.md#filesystem): pinned identity converges aliases/occurrences only in the declared shared domain. |
| FS-I06 | Refine | [Filesystem](../../guest-io-architecture.md#filesystem): pending share claims precede destructive effects; preserve claims needed by admitted effects, not only live handles. |
| FS-I07 | Consolidate | [Errors and effects](../../guest-io-architecture.md#errors-and-effects): internal failure cannot undo committed external effects. |
| FS-I08 | External dependency | [Memory authority](../../guest-io-architecture.md#memory-authority): MEM alone authorizes original-binding access. |
| FS-I09 | Consolidate | [Acquisition and retirement](../../guest-io-architecture.md#acquisition-and-retirement): semantic cleanup and native destruction differ; cleanup needs no guest execution. |
| FS-I10 | External dependency | [Synchronization](../../guest-io-architecture.md#synchronization-and-terminal-cleanup): CONC scopes forbid broad locks across blocking work; narrow per-open sequencing has no guest callback dependency. |
| FS-I11 | Consolidate | [Errors and effects](../../guest-io-architecture.md#errors-and-effects): preserve native and guest outcomes independently; undefined outputs are not assertions. |
| FS-I12 | Consolidate | [Ownership](../../guest-io-architecture.md#ownership): namespace/rights/sharing/disposition/errors remain Windows-owned, CRT state provider-owned and capabilities host-owned. |

### Filesystem gates and material risks

Source: FS.1 §11 and the corresponding unnumbered risks in §§3–9/16. The
disposition applies to the requirement, not to a declaration that its test passed.

| Source gate / covered risk | Disposition | Status and required consumer acceptance |
| --- | --- | --- |
| FS-G01 — Unicode/ANSI/relative/APFS-CS | Defer | Open. Exact namespace/code-page/upcase policy, malformed/length corpus, occurrence cwd and case/collision implementation qualification. ASCII cannot become permanent architectural identity loss. |
| FS-G02 — metadata-only/append/delete/non-normal attributes | Defer | Open. Separate requested/granted/native/share rights, metadata capability, append chunk/actor/cursor behavior and attribute owner. Do not infer data-read access from O_RDONLY. |
| FS-G03 — deletion/rename/replace | Defer | Open. API-specific visibility, duplicates, independent opens, hard links, name reuse, extended flags, same-volume effects and crash policy. An fd/refcount does not encode deletion semantics. |
| FS-G04 — external actors/cross-host-process domains | Defer | Open. Explicit enforceable coordination and recovery mechanism; no Windows-wide share or sandbox claim against uncooperative native actors. |
| FS-G05 — guest enumeration/notifications | Defer | Open. Continuation owner, close family, wildcard/short names, mutation/ordering/error behavior and EXEC delivery cutoff. |
| FS-G06 — byte-range locks/oplocks | Defer | Open. Selected lock owner, duplicate/process relation, I/O/mapping interactions and notification contract. |
| FS-G07 — streams/8.3 aliases | Defer | Open. Stream/object/share/name identity composition and enumeration metadata; no competing identity authority. |
| FS-G08 — sparse/allocation/compression/encryption/security | Defer | Open. Native capability, privilege owner, effects and failure semantics; file size and POSIX mode are insufficient. |
| FS-G09 — reparse/confinement | Defer | Open. Qualified traversal/transition/policy against named actors, including special-file pre-open effects. No-follow plus root mappings is not confinement proof. |
| FS-G10 — mapped files | External dependency | Open for a future MEM consumer. Backing/view authority, EOF/truncation faults, coherence/writeback and image/share/deletion interactions. |
| FS-G11 — UNC/remote | Defer | Open. Remote identity/reconnect, namespace/NET routing, sharing/locking/cancellation/durability; no local fallback. |
| FS-G12 — devices/pipes/async files | Defer | Open. Family-specific nonseekable/close/cancel/buffer/notification contract with IO.1b, EXEC, MEM and CONC. |
| FS-G13 — native close/partial failure/durable flush | Refine | Close ownership and exact admitted partial-error outputs are prerequisites for first file use; durable-flush and broader close profiles remain deferred. No automatic EINTR close retry or zero-progress loop; no power-loss proof from normal tests. |
| FS-G14 — production publication/lifetime | Refine | Open before first ordinary resource. Failure injection, pending acquire/last-close/cutoff, alias/reuse, effects and leak instrumentation. Bounded FS model does not prove synchronization or native race fidelity. |
| FS-G15 — import overlap/adoption | Refine | Open before coexistence with ordinary opens. Enforce both overlap directions and unidentified-creation ordering, or qualify explicit imported sharing provenance. Initial arbitrary imports excluded; captured-stream embedding behavior preserved. |

Additional unnumbered risks remain traceable: stale path caches/name replacement
→ FS-P03/09/32 and FS-G04; native object-number reuse → FS-P04/10 and FS-G14;
non-ASCII normalization loss → FS-P14 and FS-G01; conflicting sharing after an
early truncate → FS-P24/29 and FS-G14; pending acquisition resurrecting a cleaned
open → FS-P30/33 and FS-G14; storage mistaken for memory authority → FS-P42 and
the canonical MEM gate; regular-file blocking/lock cycles → FS-P46 and the
canonical EXEC/CONC gates; unsupported result guessed from host errno → FS-P40
and FS-G13. None is discharged by this design inventory.

## Networking decisions

Source: [NET.1 §15](../guest-networking-architecture.md#15-proposed-decision-ledger).

| Source decision | Disposition | Recommended selection and canonical destination | Remaining obligation |
| --- | --- | --- | --- |
| NET-D01 | Adopt | Windows socket semantics over concrete Darwin native ownership. [Networking](../../guest-io-architecture.md#networking) | No generic service locator/socket hierarchy or second resource authority. |
| NET-D02 | Consolidate | Creation/accept/duplication use original-binding grants and pending publication settlement. [Acquisition and retirement](../../guest-io-architecture.md#acquisition-and-retirement) | SOCKET namespace distinct from HANDLE; consumption classified before close retirement; duplication deferred. |
| NET-D03 | Refine | Winsock count/profile belongs to occurrence, provider identity to RTP; selected WSA/Win32 interfaces share the existing Thread last-error cell, with distinct error policies. [Providers and imports](../../guest-io-architecture.md#providers-and-imports) | Exact 2.2 startup, WSADATA output, matched/final cleanup, thread/occurrence and error preservation qualification. |
| NET-D04 | Refine | Deliver bounded nonblocking IPv4 TCP client first, server accept next, UDP separately; zero-time select only. [Networking](../../guest-io-architecture.md#networking) | Selected bounds are profile decisions, not native limits; UDP ICMP/error gate is not waived by controlled-peer success. |
| NET-D05 | Defer | Blocking extension may use native nonblocking calls plus scoped waits; no default worker pool. [Synchronous operations](../../guest-io-architecture.md#synchronous-operations) | EXEC/MEM/CONC interruption, progress and terminal-drain contract before positive/indefinite waits. |
| NET-D06 | Refine | Socket-owned connect-attempt incarnation and coherent completion/error observation; preserve backend-consumed SO_ERROR for qualified guest consumption. [Networking](../../guest-io-architecture.md#networking) | Repeated select/get-option/connect and pending/success/refusal predicates; no heap async record solely for connecting state. |
| NET-D07 | Adopt | Keep connection, read/write directions, UDP messages, binding, operation and native lifetime distinct. [Networking](../../guest-io-architecture.md#networking) | Selected close/shutdown/accept inheritance tests; positive/abortive linger and dup remain gated. |
| NET-D08 | External dependency | Consume shared MEM A/B contract for every deferred payload/scalar/address/set/metadata operand. [Memory authority](../../guest-io-architecture.md#memory-authority) | Reject unsupported overlaps before effects; mapping and relevant content stability require independent proof. |
| NET-D09 | Adopt | Explicit endpoint/profile permission and honest shared host namespace. [Providers and imports](../../guest-io-architecture.md#providers-and-imports) | Permission and Winsock compatibility checked independently; no isolation/exclusivity against unrelated actors. |
| NET-D10 | Adopt | Exclude arbitrary native socket imports and cross-process duplication initially. [Providers and imports](../../guest-io-architecture.md#providers-and-imports) | Borrow/dup/transfer must later declare aliases, state, mode, shutdown, registration and close authority. |
| NET-D11 | Consolidate | Future retained networking uses IO.1b's six dimensions. [Retained operations](../../guest-io-architecture.md#retained-operations) | Carrier-specific cancellation/immediate completion/notification gates; do not implement infrastructure without a consumer. |
| NET-D12 | Defer | Resolver graphs are provider-owned guest allocations through MEM with matching free; native graph freed after conversion. [Providers and imports](../../guest-io-architecture.md#providers-and-imports) | Resolver blocking/drain, bounded graph conversion and deterministic reference tests; no host pointer publication. |
| NET-D13 | Consolidate | Width-independent owners plus guest-specific namespace/ABI/errors and native-host mechanisms. [Extensibility](../../guest-io-architecture.md#extensibility-and-performance) | ARCH/CPU remain authoritative; Linux and x86-32 remain stress cases, not supported targets. |
| NET-D14 | External dependency | Existing EXEC terminal result follows all native safety settlement. [Synchronization](../../guest-io-architecture.md#synchronization-and-terminal-cleanup) | No detached worker/callback after terminal return; any exception requires EXEC/RTP/embedding review. |
| NET-D15 | Adopt | Preserve source/producer/workflow/inventory/semantic identities and historical failure classifications. [Verification gates](../../guest-io-architecture.md#verification-gates) | NET.1a strengthens model/diagnostics/input evidence; unchanged native data does not establish translated support. |

### Networking invariant dispositions

Source: NET.1 §16. Each entry retains its family refinement even where the shared
mechanism is consolidated.

| Source invariant | Disposition | Canonical destination and preserved constraint |
| --- | --- | --- |
| NET-I01 | Consolidate | [Representations](../../guest-io-architecture.md#representations): occurrence/binding/resource/native-owner identities are not integer equality. |
| NET-I02 | Adopt | [Networking](../../guest-io-architecture.md#networking): connection/directions/resource/binding/operation lifetime remains a product of independent state. |
| NET-I03 | Consolidate | [Synchronous operations](../../guest-io-architecture.md#synchronous-operations): socket-specific and host-policy admission precede native use. |
| NET-I04 | Consolidate | [Representations](../../guest-io-architecture.md#representations): late event/cancel/completion/cleanup never re-resolves reused SOCKET/fd. |
| NET-I05 | Consolidate | [Acquisition and retirement](../../guest-io-architecture.md#acquisition-and-retirement): creation/accept/dup publication settles once or closes its own unpublished acquisition. |
| NET-I06 | Consolidate | [Acquisition and retirement](../../guest-io-architecture.md#acquisition-and-retirement): one close/transfer owner, after native last use. |
| NET-I07 | Consolidate | [Errors and effects](../../guest-io-architecture.md#errors-and-effects): sent/consumed bytes and accepted connections survive late faults/cancellation. |
| NET-I08 | Adopt | [Networking](../../guest-io-architecture.md#networking): readiness reserves no transfer capacity and establishes no terminal transfer by itself. |
| NET-I09 | Adopt | [Networking](../../guest-io-architecture.md#networking): shutdown/half-close changes directions separately from reference retirement. |
| NET-I10 | Consolidate | [Retained operations](../../guest-io-architecture.md#retained-operations): cancel request/acknowledgement is not native completion; future gate remains. |
| NET-I11 | External dependency | [Memory authority](../../guest-io-architecture.md#memory-authority): original MEM bindings, never replacement VA lookup. |
| NET-I12 | External dependency | [Retained operations](../../guest-io-architecture.md#retained-operations): only EXEC admits guest delivery/callbacks. |
| NET-I13 | Adopt | [Networking](../../guest-io-architecture.md#networking): TCP prefix/EOF and UDP zero/truncation/message contracts remain distinct. UDP consumer deferred. |
| NET-I14 | Refine | [Retained operations](../../guest-io-architecture.md#retained-operations): registration incarnation and queued delivery provenance differ; detached logical stale records are not native registration borrowers. |
| NET-I15 | Refine | [Infrastructure](../../guest-io-architecture.md#infrastructure): reserve socket/acquisition/staging budgets now; queue/registration budgets accompany their future consumer. |
| NET-I16 | Adopt | [Providers and imports](../../guest-io-architecture.md#providers-and-imports): explicit shared actor scope, independent guest permission and host policy. |
| NET-I17 | External dependency | [Synchronization](../../guest-io-architecture.md#synchronization-and-terminal-cleanup): cleanup requires no guest execution and precedes existing public terminal return. |
| NET-I18 | Consolidate | [Extensibility](../../guest-io-architecture.md#extensibility-and-performance): Windows rules do not become universal future-guest resource policy. |

### Networking risks and verification gates

Source: NET.1 §17. Each risk and its named gate remain paired and individually
visible. `Defer` never means a risk can be ignored in an admitted neighbor.

| Risk / original gate | Disposition | Status, required acceptance and owner |
| --- | --- | --- |
| NET-K01 / NET-V01 — stale socket/fd/registration | Refine | Open production identity/reuse/close-submission tests before sockets. Future registration/reuse consumer additionally proves removal/drain; NET.1a model is bounded logical evidence. |
| NET-K02 / NET-V02 — accept publication failure | Refine | Open before accept. Inject failed slot/output/cutoff after native accept; settle exactly that owner and retain remote external effects. |
| NET-K03 / NET-V03 — consumed SO_ERROR | Refine | Open before connect/select/SO_ERROR. Qualify repeated pending/success/refusal observations, guest consumption and late output fault without false success or replay. |
| NET-K04 / NET-V04 — UDP zero/truncation | Defer | Open before UDP. Exact prefix/error/source output, discarded remainder, zero message and next-queue behavior; no stream EOF or short-datagram fiction. |
| NET-K05 / NET-V05 — blocked retirement | External dependency | Open for EXEC/CONC before blocking/select waits/resolver. No detached native ownership to make terminal return prompt; scoped native TCP calls alone do not satisfy this future gate. |
| NET-K06 / NET-V06 — reused memory binding | External dependency | Open before deferred socket operand use. MEM A/B, revoke/reuse, original output identity, stack lifetime and independent/overlapping output tests. |
| NET-K07 / NET-V07 — duplicated owner postpones close | Defer | Open before duplication/import/linger. Qualify alias, shutdown, close consumption and peer observations; native dup is not universal cancellation. |
| NET-K08 / NET-V08 — startup/provider/error scope | Refine | Open before Winsock foundation. Exact version/WSADATA, balanced/unmatched/final cleanup, reinit without resurrection, occurrence/thread isolation and WSA/Win32 alias/preservation. |
| NET-K09 / NET-V09 — reuse/exclusivity/host actors | Refine | Basic bind conflict/endpoint policy must be qualified before server; wildcard, reuse/exclusive and multi-actor promises remain deferred. Shared host namespace is explicit. |
| NET-K10 / NET-V10 — accepted inheritance | Refine | Mode and selected option inheritance open before accept; event/message registration inheritance deferred with those APIs. No accidental blocking accepted socket. |
| NET-K11 / NET-V11 — cancellation/write-read conflation | Defer | Open for first retained carrier. Pending read/write, positive progress, immediate completion and exactly-once native terminal arbitration require separate cases. |
| NET-K12 / NET-V12 — ABI/layout | External dependency | Open for each admitted API under CPU/ARCH. SDK layout facts plus real translated signed-length/width/overflow/overlap/address/count tests. Native-only specimen is insufficient. |
| NET-K13 / NET-V13 — false evidence | Adopt | Historical evidence obligation is strengthened by NET.1a and revalidated separately. Preserve source scope, actual stage/diagnostic/input inventory, independent causal replay and failures; production evidence still absent. |
| NET-K14 / NET-V14 — arbitrary error map/UDP ICMP | Refine | Open per API/mode/state. TCP contextual errors are initial gates; UDP requires its selected prior-datagram ICMP/asynchronous-error reporting, consumption/readiness and post-error usability before production admission. Controlled-peer success does not discharge it. |

### Unnumbered networking refinements and deferred extensions

NET-P keys below index source requirements not exhausted by the numbered decision
rows. They point to the canonical selection and keep each extension named.

| Item / source location | Disposition | Selection or named later requirement |
| --- | --- | --- |
| NET-P01 — §2 identity table / §3 provider and error state | Consolidate | [Ownership](../../guest-io-architecture.md#ownership): occurrence owns startup, socket owns transport/attempt/error, scoped call owns results, RTP owns provider selection, Thread owns selected last-error storage; future provider-owned resolver graphs use MEM allocation/access authority. No endpoint tuple deduplication. |
| NET-P02 — §4 creation/mode/budgets | Refine | [Networking](../../guest-io-architecture.md#networking): first TCP uses AF_INET/SOCK_STREAM with 0 or IPPROTO_TCP; Selected 1,024-binding and 64-KiB staging ceilings. Creation preserves guest blocking default; FIONBIO explicitly selects nonblocking use. Selected WSASocketW flags remain a separately qualified extension. |
| NET-P03 — §4/§6 and semantics §4, select profile | Refine | [Networking](../../guest-io-architecture.md#networking): zero timeval, count ≤64/set, independent writable sets; one requested set per socket except pending connect in write/exception with mutually exclusive terminal membership. General cross-set cardinality, within-set duplicates and unsupported overlaps remain gated. Use scoped native poll conversion; guest SOCKET never indexes a native FD_SET. Preserve input timeout; all sets empty/null is its own qualified invalid-input case. |
| NET-P04 — §4/§5.1, client/server/half-close | Refine | [Networking](../../guest-io-architecture.md#networking): positive TCP lengths, flags zero, actual partial counts, SD_SEND, endpoint queries; server adds policy-admitted bind/listen/accept and inherited mode/options. SD_RECEIVE/SD_BOTH, zero-length stream requests, reconnect-after-failure/shutdown and repeated pending connect require named additional profiles. |
| NET-P05 — §5.2 and semantics §3, UDP | Defer | [Networking](../../guest-io-architecture.md#networking): subsequent unconnected controlled-peer IPv4 sendto/recvfrom, flags zero, at most 65,507 payload bytes, zero datagrams and detected MSG_TRUNC; requires NET-V04 and selected NET-V14 before admission. Connected filtering, overrides/reconnect, shutdown, fragmentation, broadcast/multicast remain separate. |
| NET-P06 — §5.3, close consumption | Refine | [Acquisition and retirement](../../guest-io-architecture.md#acquisition-and-retirement): first default no-linger close; socket shutdown is distinct. Positive-linger WSAEWOULDBLOCK is nonconsuming; abortive/positive linger and duplicate closure deferred, not normalized to file close. |
| NET-P07 — §6, connect observations | Adopt | [Networking](../../guest-io-architecture.md#networking): zero SO_ERROR without completion evidence is pending, not success. Native refusal writability becomes Windows exception membership; native getpeername EINVAL after refused closed directions is not generic bad input. Retain attempt identity and guest error until its qualified consumption. |
| NET-P08 — §6.1, native mechanism choice | Refine | [Infrastructure](../../guest-io-architecture.md#infrastructure): scoped native nonblocking calls and poll for initial zero-time readiness; defer kqueue, dispatch and workers to actual registration/wait consumers. Native removal/cancel-safe handoff precedes descriptor reuse. |
| NET-P09 — §6.2, event/message/WSAPoll | Defer | [Retained operations](../../guest-io-architecture.md#retained-operations): registration replacement/rearming/inheritance and queued WSAAsyncSelect messages have carrier-specific provenance; stopping posting does not universally erase queued messages. WSAPoll flags/cardinality are a distinct consumer. |
| NET-P10 — §7, overlapped/IOCP/APC/registered I/O | Defer | [Retained operations](../../guest-io-architecture.md#retained-operations): named carrier must qualify immediate/pending completion, vectors versus payload lifetime, cancellation/read-write, registration buffers, queue budgets and cleanup without guest execution. No separate networking async lifecycle. |
| NET-P11 — §8, operand ABI | External dependency | [Memory authority](../../guest-io-architecture.md#memory-authority): signed lengths before conversion; Windows counted fd_set, sockaddr, 32-bit-long timeval and independent value-result lengths. Reject unsupported output overlap before effect; native staging is not guest memory authority. |
| NET-P12 — §9 and semantics §6, selected options | Refine | [Networking](../../guest-io-architecture.md#networking): SO_TYPE/SO_ERROR get, buffers get/set and TCP_NODELAY get/set; KEEPALIVE default getter only initially, enabled set/get separately qualified. Four-byte BOOL input does not imply four-byte output: observed NODELAY and default KEEPALIVE queries return one byte; unrelated integer options remain four-byte. Darwin NODELAY true may be 4. Preserve offered/returned extents and untouched bytes. |
| NET-P13 — §9, advanced options | Defer | [Networking](../../guest-io-architecture.md#networking): timeout DWORD/native timeval, linger units, reuse/exclusive behavior, buffer rounding, keepalive timers, broadcast and V6ONLY require individual transport/phase/error qualification. No successful no-op for unknown options. |
| NET-P14 — §9/§10, errors/policy/signal handling | Consolidate | [Errors and effects](../../guest-io-architecture.md#errors-and-effects): capture native errno immediately and classify operation/mode/state; policy rejection and profile rejection are distinct. Per-socket SIGPIPE mechanism may be qualified; guest networking cannot change embedder-global signal disposition. |
| NET-P15 — §10, host action boundaries/imports | Adopt | [Providers and imports](../../guest-io-architecture.md#providers-and-imports): explicit create tuple/budget, bind/listen endpoint, connect/sendto destination and accepted-peer policy; import/diagnostic/resolver permission separate. Reject arbitrary borrow/dup/transfer socket origins initially. |
| NET-P16 — §11, DNS/address identity | Defer | [Providers and imports](../../guest-io-architecture.md#providers-and-imports): numeric/controlled localhost resolver before permitted host DNS, owned guest graph/matching free, deterministic fixtures; legacy hostent reuse and interface enumeration separately scoped. |
| NET-P17 — §4.1, IPv6/raw/provider/ancillary/scatter | Defer | [Networking](../../guest-io-architecture.md#networking): IPv6 scope/mapped/dual-stack and V6ONLY; raw privilege; provider extensions/callback ABI; OOB/ancillary layout; scatter/gather each buffer's extent/authority; registered I/O buffer/queue ownership. No first TCP prerequisite. |
| NET-P18 — §§12–14, concurrency/retirement/reuse | Consolidate | [Synchronization](../../guest-io-architecture.md#synchronization-and-terminal-cleanup): no broad lock over wait/callback; independent occurrences/kernel progress remain concurrency actors. Preserve public terminal safety; Linux FD/epoll/io_uring and x86-32 are boundary tests only. Reject complete direct-wrapper architecture; defer broker/virtual interface. |
| NET-P19 — §14, performance | Adopt | [Extensibility](../../guest-io-architecture.md#extensibility-and-performance): concrete owners, one admitted lookup and scoped metadata avoid mandatory allocations/queues; measure actual lookup/staging/conversion/state costs with first correct consumer. No architecture-only speed claim. |
| NET-P20 — §18, N1–N8 candidate sequence | Consolidate | [Infrastructure](../../guest-io-architecture.md#infrastructure): occurrence → owned socket → TCP client → server → UDP → separately gated blocking/resolver/retained consumers; these are readiness dependencies, not an IO.2b backlog. Filesystem work does not depend on NET. |

## Corrected evidence and decision-acceptance boundaries

| Source review item | Disposition | Preserved limitation / canonical relevance |
| --- | --- | --- |
| FS.1a lifecycle trace/schedule correction | Adopt | Model v2 records actual actions, incarnations and cutoffs; v1 remains aggregate-transition evidence. No model proves real synchronization, or sharing removal before native effects not modeled. |
| FS.1a historical inventory correction | Adopt | Mandatory ledger binds successful and failed receipts/raw/setup logs. Historical archive/executable bytes absent from FS cannot acquire new offline authentication claims. |
| FS.1a historical producer-command correction | Adopt | Original producer bytes select exact stages/argv/timeouts/instrumentation. Strengthened validator does not rewrite original audit or create native reexecution evidence. |
| NET.1a F1 stale readiness/cutoff necessity | Adopt | Schema 3 separately challenges socket, registration and native-number reuse, and eligible delivery across cutoff. Logical events can outlive native borrowers without authorizing old-context access. |
| NET.1a F2 diagnostic-bearing execution | Adopt | Successful execution requires empty stderr in the qualified contract; preserved historical failures keep original labels. Valid observations alone cannot suppress sanitizer diagnostics. |
| NET.1a F3 actual Go input/driver provenance | Adopt | Qualified explicit input/launcher/driver/model identities differ from historical package-command claims. Old receipts are never promoted to proof of an untracked-file-free checkout. |
| FS.1 §17 profile/domain/cursor/effect policy choices | Requires maintainer decision | Recommended selections are made in the canonical document, rather than left as alternatives. Approval accepts bounded cooperative actor scope, staged disposition order, explicit cursor and preserved stream imports; implementation gates stay open. |
| NET-D03/04/09 bounded provider/TCP/host profile | Requires maintainer decision | Canonical recommendation selects existing error-cell reuse, TCP before UDP, explicit direct host permission and profile bounds. Approval does not assert complete Winsock 2.2 or host isolation. |

The historical packages remain authoritative for what was actually observed and
which experiment ran. The canonical document becomes the single architectural
recommendation after this PR's review; no row above converts a native observation,
model result, research merge or design walkthrough into an implemented behavior.
