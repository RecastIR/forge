# IO.2a implementation readiness and cross-track handoffs

**Recommended planning inputs; pending maintainer architectural acceptance.**
The [canonical architecture](../../guest-io-architecture.md) owns the decisions,
profiles and gates. This document assesses their implementation dependencies at
`d506ded76d20c8575bbf78373a9eb147659e0770`; it is not the IO.2b backlog and
introduces no supported API. The [baseline record](baseline-and-validation.md)
identifies current source behavior and actual validation. The
[consumer walkthroughs](consumer-walkthroughs.md) validate composition only.

## How to read readiness

These are the task's exact classifications:

| Classification | Meaning here |
| --- | --- |
| Existing and verified | The bounded existing contract has inspected implementation and applicable existing checks; this does not verify a new consumer. |
| Existing but requires consumer qualification | A usable mechanism exists, but the proposed composition, API or profile still requires its own proof and tests. |
| Requires bounded infrastructure implementation | The selected owner/contract is sufficiently specified; a small mechanism or concrete adapter must be implemented with the consumer. |
| Requires an external-track contract | A missing contract belongs to MEM, EXEC, CONC, RTP, CPU, ARCH or HOST. IO cannot manufacture or overwrite that authority. |
| Deferred | A named later capability retains its obligations but is not a prerequisite for the selected initial consumers. |
| Blocked by unresolved architectural decision | An excluded expansion cannot be planned as admitted until its material policy/semantics are selected and accepted. |

All first-slice choices below have a recommendation. There is no hidden choice
of memory authority, close semantics or sharing policy left to implementation.
They still require maintainer acceptance of this architecture. The last
classification identifies excluded expansion profiles, not an excuse to leave
the initial design unspecified. All production gates **IO-G02–IO-G17 remain
open**. Research preservation under IO-G01 does not close them.

## Prerequisite readiness matrix

P-identifiers are local cross-reference keys, not new tasks or another decision
ledger. “Required now” means before the named consumer is admitted; mechanisms
can be introduced alongside that consumer rather than in a separate framework PR.

| Key / prerequisite | Classification | Required consumer and qualification boundary |
| --- | --- | --- |
| P01 — Stable occurrence, managed invocation, RUNNING lifetime and terminal propagation | Existing and verified | Reuse for every first consumer. Existing close/run BUSY behavior, native finishing and public terminal sequencing are verified within the baseline's current scope. New I/O settlement remains IO-G05. |
| P02 — MEM checked copy, allocation/backing identity, page-state and transactional publication authority | Existing and verified | Reuse for all guest operands. No new guest map, raw native pointer authority or retained original-binding claim follows. |
| P03 — Whole-call stability A for the exact service and embedding profile | Existing but requires consumer qualification | First files and nonblocking sockets require a complete no-callback/re-entry/conflicting host mutation proof, including lent content, permissions and stack lifetime. IO-G04 tests independent outputs, overlap admission and late realization exhaustion. |
| P04 — Windows x64 catalogue, argument lowering and typed service buffers | Existing but requires consumer qualification | Each new API supplies exact argument widths, signedness, stack slots, layout, returns and output/error/effect order. IO-G10 and NET-V12 apply to the actual translated call, not just a native SDK layout. |
| P05 — Bounded ordinary-HANDLE and SOCKET bindings, internal incarnations, type/rights lookup and quota reservation | Requires bounded infrastructure implementation | First ordinary file, then first owned socket. IO-G02 tests selected codec, legacy values, wrong namespace/type, sentinels, reuse, exhaustion and no native-identity exposure. Shared implementation is static and only as broad as these two consumers require. |
| P06 — Scoped acquisition reservation, operation grant and family/native settlement | Requires bounded infrastructure implementation | Open/close, create, socket and accept consumers. IO-G03 must test moved/abandoned reservations, failed publication, cutoff, last-reference cleanup, original identity and exactly-once owner release. Ordinary synchronous calls need no allocated registry entry. |
| P07 — Concrete native acquire/adopt/release paths and local outcome values | Requires bounded infrastructure implementation | Extend the existing concrete owner for ordinary file/socket acquisition. Capture native result/error before cleanup; preserve consumed/not-consumed responsibility under IO-G03/IO-G10 and FS-G13. Existing capture-only construction is insufficient. |
| P08 — Occurrence filesystem context and explicit native root capabilities | Requires bounded infrastructure implementation | First owned OPEN_EXISTING: mapped drive-absolute paths, bounded ASCII/UTF-16 decoding, local case-insensitive APFS, retained traversal capabilities and policy admission. IO-G06 qualifies parsing, unsupported neighbors and fault-before-effect behavior. |
| P09 — Cooperative filesystem domain, pinned object identity, open instance, bidirectional sharing and cursor | Requires bounded infrastructure implementation | Required for the first ordinary open, even if its first translated fixture only reads. IO-G07 covers both sharing directions, hard-link/drive aliases, independent opens, same-open position and release ordering. Private opens use the canonical positioned-I/O cursor; captured streams preserve native position. |
| P10 — Captured-stream overlap inventory, pending object/name admission and unidentified-creation exclusion | Requires bounded infrastructure implementation | Ordinary files must coexist with existing captured regular streams without manufacturing unknown Windows sharing provenance. IO-G08/FS-G15 require exclusion in both acquisition orders. CREATE_NEW additionally needs the unidentified-object reservation before its external creation effect. |
| P11 — Existing standard-stream/provider contract | Existing and verified | Preserve current captured descriptors, legacy handles, provider buffers/errno, signal policy and terminal flush/release. IO-G09 verifies compatibility when new resource state is composed; migration into the new table is not required. |
| P12 — Native provider finishing through explicit resource dependencies | Existing but requires consumer qualification | Any new provider borrower must keep its endpoint valid through permitted native finishing, without reopening a retired binding or running guest cleanup after EXEC cutoff. IO-G05/IO-G09; arbitrary CRT fd/FILE integration is later RTP work. |
| P13 — Winsock occurrence balance/epoch/provider selection and error-cell semantics | Requires bounded infrastructure implementation | Before socket creation. IO-G09/NET-V08 qualify the selected startup version, exact WSADATA, balanced/unmatched/final cleanup, reinitialization, thread/occurrence isolation and WSA/Win32 setter alias. Reuse the current core thread cell; no provider-discovery framework is needed. |
| P14 — Socket transport state, explicit nonblocking mode, bounded transfer and connection/readiness adaptation | Requires bounded infrastructure implementation | First TCP client: native nonblocking owner, guest FIONBIO admission, one owned connection attempt, effectful SO_ERROR observation, exact zero-time select and selected options. IO-G10/IO-G11 and NET-V01/V03/V12/V14 remain open. |
| P15 — Original-binding checked access B | Requires an external-track contract | Required only when A cannot be established, especially operands surviving invocation or permitted mutation. MEM must define original identity/range/access plus mutation-ordered revalidation and access. It is not a prerequisite for a first consumer that has actually qualified A. |
| P16 — Interruptible I/O blocking, independent retirement or retained completion | Requires an external-track contract | New EXEC/CONC wait/cutoff/drain and MEM authority are required before those profiles; IO-G14. Current scoped local-file calls accept eventual return and do not promise bounded cancellation. |
| P17 — Carrier machinery, general CRT descriptors/FILE, broader FS and networking capabilities | Deferred | Introduce only with a named API/carrier/provider consumer. Preserve IO-G14/IO-G15 and all source gates; no queue, worker pool, generic scheduler, broker or universal object hierarchy is an initial prerequisite. |
| P18 — Arbitrary imported aliases or a terminal contract allowing detached native work | Blocked by unresolved architectural decision | Both are excluded by the selected architecture. Admitting them would require a new origin/sharing/authority or externally visible lifecycle decision from the responsible maintainers, followed by qualification. Retaining storage is not an implicit exception. |

The small binding/settlement mechanism has demonstrated file and socket
consumers. The filesystem domain has a file consumer only; connection state has
a socket consumer only. A provider descriptor table, notification carrier or
retained-operation registry cannot justify itself by its possible future use.

## Smallest useful end-to-end consumer

The recommended first translated program opens a known regular file through
`CreateFileW(OPEN_EXISTING)` in an explicitly mapped read-only drive namespace,
with `GENERIC_READ` and an admitted sharing mask, reads a bounded prefix through
`ReadFile`, closes its HANDLE, and reports the observed bytes/count through the
existing standard-output route. It then exits through the current managed
terminal path. The selected local APFS/ASCII profile and a transfer no larger
than the canonical 64 KiB bound keep the admission surface finite.

This is useful because it connects real guest path decoding, resource identity,
native acquisition, guest-memory publication and terminal cleanup in one
translated execution. It does not need general guest concurrency, IOCP/APC,
complete filesystem compatibility, sockets, new architectures or a native
asynchronous engine. It nevertheless needs real object/share/cursor ownership;
those semantics cannot be postponed simply because the first fixture has one
open handle.

Admission of that slice depends on P01–P12 as applicable, especially the
consumer-qualified A contract and explicit acceptance that a synchronous local
file call may block the initiating carrier. Host close continues to report BUSY
while the occurrence runs. No hard timeout or asynchronous destruction promise
is added. Initial owned opens do not share native cursor/status state with an
uncontrolled import. The standard-stream route retains its established shared
native-state and embedding contract.

Required consumer evidence includes success, EOF/short read, invalid rights and
binding, bounded-path rejection, no-effect failure before native submission,
allocation/publication failure after actual file progress, and all terminal
outcomes with live resources. The native reference and translated fixture must
declare actual byte/count/error/position observations and supported profile;
the research lifecycle models alone cannot satisfy that acceptance.

## Consumer readiness

The status is the limiting new prerequisite, not a claim that other referenced
prerequisites are already discharged. IO-C identifiers connect directly to the
walkthroughs.

| Consumer | Classification | Required prerequisites and gates |
| --- | --- | --- |
| Existing standard-stream write/terminal cleanup, IO-C01 | Existing and verified | Current production slice only, P01/P02/P11. Verify preservation under IO-G09 when composing new state; this is not permission to expand legacy close/import behavior. |
| First ordinary OPEN_EXISTING resource and close, IO-C02 foundation | Requires bounded infrastructure implementation | P05–P10 with P01/P02; IO-G02/03/05/06/07/08/10. A host-side owner test can qualify the foundation before translated API support is claimed. |
| Translated CreateFileW/ReadFile/CloseHandle, IO-C02/IO-C06 | Requires bounded infrastructure implementation | Foundation plus P03/P04/P07/P12; IO-G04/05/09/10. The actual consumer must prove whole-call stability and late-failure effect handling. |
| Conflicting independent opens, IO-C04 | Requires bounded infrastructure implementation | P09 is required from the first open. IO-G07 must reject conflicts bidirectionally before conflicting access/effects are admitted; a later translated multi-open fixture broadens evidence rather than inventing sharing afterward. |
| CREATE_NEW and failed publication, IO-C03 | Requires bounded infrastructure implementation | P06/P08/P09/P10; IO-G03/08/10 and FS-G14/15. Reserve before native creation; cleanup releases ownership without deleting the created file to pretend the effect did not occur. |
| Same-open duplication/source closure, IO-C05 | Requires bounded infrastructure implementation | P05/P06/P09; IO-G02/03/07. Native duplication is unnecessary for the selected same-process route; existing share categories and cursor remain owned by the same open. Additional flags/cross-process behavior stay gated. |
| Winsock startup and owned socket close, IO-C07 | Requires bounded infrastructure implementation | P01–P07/P12/P13; IO-G02/03/04/05/09/10. Balanced startup and socket creation can be tested before transfers or readiness exist. |
| Nonblocking TCP connect/select/SO_ERROR and transfer/half-close, IO-C08/09 | Requires bounded infrastructure implementation | P03/P04/P13/P14; IO-G10/11 plus prior resource gates. No retained-operation object solely for kernel connection progress. |
| TCP listener/accept, IO-C10 | Requires bounded infrastructure implementation | Owned sockets/TCP plus explicit bind/listen/inbound policy, accept reservation and inherited state; IO-G12 and NET-V02/V09/V10. Native success followed by failed guest publication must close the new owner and preserve the accepted external effect. |
| Unconnected controlled-peer UDP, IO-C11 | Deferred | Subsequent concrete milestone, not part of first TCP acceptance. IO-G13 requires NET-V04 truncation/zero-message/address-output and **NET-V14 ICMP/asynchronous-error** qualification. A successful echo does not discharge the error gate. |
| Retirement with live initial resources, IO-C12 | Requires bounded infrastructure implementation | P06/P12 and every admitted family; IO-G03/05/09. It is part of each consumer, not a final cleanup feature to postpone. |
| Retained completion after binding removal, IO-C13 | Requires an external-track contract | P15/P16 plus the named carrier's own implementation; IO-G14. Original resource/native identity survives, obsolete guest-binding lookup does not regain authority, and terminal settlement needs no guest execution. |
| Wider Unicode, case-sensitive host adaptation, deletion/rename, maps, locks, remote FS, advanced Winsock | Deferred | IO-G15/16 and each original FS-G/NET-V gate stay named. Their absence does not block the bounded file/TCP profiles. |

## Recommended implementation ordering

These are dependency groups for deriving IO.2b, not ticket text, estimates or a
complete task backlog. Each group should produce an independently reviewable
consumer contract and evidence; do not build all infrastructure in advance.

| Order | Group | Why here / dependency |
| --- | --- | --- |
| 1 | Small binding, scoped acquisition/admission and concrete ownership foundations | Necessary for the first ordinary owner. Validate bounded representations, failure settlement and cutoff before exposing a new guest identity. |
| 2 | Existing standard-stream composition verification | Preserve existing behavior while adding occurrence state. Do not force migration or broaden legacy APIs merely for uniformity. |
| 3 | First owned ordinary OPEN_EXISTING resource | Introduces path context/domain/object/share/cursor with its concrete file consumer. |
| 4 | First translated synchronous file consumer | Qualifies the complete ABI → resource → MEM → native → result → terminal path under A. |
| 5 | Write-capable OPEN_EXISTING and same-open duplication, then CREATE_NEW | Follows the canonical FS-P2/FS-P3 profiles after the read-only FS-P1 consumer. Additional admitted sharing cases broaden evidence of the existing domain; creation/import overlap and pending-reference behavior retain separate gates. Destructive existing-object dispositions are later still. |
| 6 | Winsock occurrence/error/provider foundation | Establishes startup epochs and shared error-cell semantics independently of socket transfer code. File APIs need not depend on this group. |
| 7 | First owned socket | Uses common bounded mechanisms with socket-specific native ownership and retirement. No file cursor/share policy is inherited. |
| 8 | First nonblocking TCP client | Adds bounded transfer, connection outcome and zero-time readiness; requires exact memory/output/error qualification. |
| 9 | TCP server acceptance | Adds listener and accepted-socket acquisition, host-policy and inherited mode/option gates. |
| 10 | Unconnected controlled-peer UDP | Adds datagram semantics and the explicit ICMP/asynchronous-error gate; it is not folded into TCP. |
| 11 | Named blocking/retained/carrier extensions | Begin only with their external-track contracts and a concrete escaping obligation; preserve terminal settlement and original-binding access. |

### Dependency graph

Solid edges are technical dependencies. Dotted edges express recommended
delivery order only: filesystem semantics are not technical prerequisites for
Winsock, and implementing a TCP server is not proof or a requirement for UDP.

```mermaid
flowchart TD
  A["Small bindings and scoped ownership"] --> S["Standard-stream compatibility"]
  A --> F["Owned ordinary file"]
  F --> T["Translated synchronous file"]
  S --> T
  T --> C["Create and duplicate extensions"]
  A --> W["Winsock occurrence"]
  T -. "delivery order" .-> W
  W --> O["Owned socket"]
  O --> N["Nonblocking TCP client"]
  N --> L["Listener and accept"]
  O --> U["UDP with ICMP gate"]
  L -. "delivery order" .-> U
  X["MEM and EXEC retained contracts"] --> R["Named retained consumer"]
  O --> R
```

The retained-consumer branch is illustrative for a future socket operation; a
future file carrier instead depends on its file owner. It is not an obligation
to finish the TCP/UDP sequence before beginning an independently justified
external-track contract.

## Cross-track handoff ledger

An architectural dependency identifies an authority that IO must respect.
An implementation dependency names a missing capability that actually blocks a
particular consumer. They are not interchangeable. The owning track reviews
any amendment to its contract; IO.2a makes no such amendment.

| Track | Architectural dependency | Immediate implementation need and precise acceptance | Conditional later dependency; consumer and gate |
| --- | --- | --- | --- |
| MEM | Sole allocation/backing/view/page/access authority; retention is not access; checked mutation/publication ordering remains MEM-owned. | **No new memory authority required for a proven A profile.** Audit each service from operand admission through final copy, including host content aliases and live stack. Reuse checked copy/staging; test invalidation exclusions, overlapping output rejection, independent outputs and late realization exhaustion without replay. IO-G04. | For a receive/read/metadata access surviving mutation or invocation, provide a MEM-owned original binding with range/rights/identity and mutation-ordered validation plus actual access. Acceptance: unmap/remap at same VA, backing replacement, permission narrowing, stack retirement and independent output failures cannot redirect access; resource retention cannot revive authority. IO-G04/14, IO-EV02 and NET-V06. |
| EXEC | Owns admitted execution, pending-result cutoff, guest callbacks and public terminal state. Internal terminal publication and later public result return remain distinct. | Current single-primary synchronous invocation and RUNNING pin suffice if the consumer qualifies callback-free eventual-return execution. Keep close BUSY, release broad locks around native work, finish native provider/resource obligations before public EXITED/FAULTED. Test normal return, exit, guest fault, unsupported and runtime failure. IO-G05. | For explicit interruptible waits or work escaping the invocation, define blocking admission/park/wakeup, cancellation versus native terminal, final-use drain, and cutoff with no new guest entry. Acceptance must prove no owner/callback survives public terminal return and no progress cycle needs a held lock or sealed guest route. IO-G14/NET-V05. |
| CONC | Owns synchronization/progress and future guest shared-memory ordering; guest single-thread restriction is not process/domain/kernel isolation. | Review short occurrence/namespace/family/domain critical sections and logical reservations. Prove lookup obtains original identity/grant before removal can proceed; publication/cutoff and pending acquisition/last-close have one order. Cross-occurrence sharing admission must work now, without broad locks held across native block or guest callbacks. IO-G02/03/07/08. | Real guest concurrency, blocking waits, retained callbacks and native registration reuse need observe/register/consume ordering, cancellation/terminal arbitration, mutation coordination and borrower-drain proof. Logical model interleavings are not concurrent implementation evidence. IO-G14/16. |
| RTP | Provider owns CRT fd/FILE state, buffering, errno, provider identity and guest-visible initialization/cleanup. Platform resources have one native owner/cursor. | Preserve current legacy standard-stream capture and native finishing. A provider explicitly owns/borrows a platform dependency rather than a bare fd; finishing uses its admitted dependency before owner release, never a retired guest lookup or post-cutoff callback. Winsock records the selected provider without requiring a provider catalogue. IO-G09. | First `_open_osfhandle`/`_get_osfhandle`, general FILE/fd transfer, second native provider or loader termination root needs coherent origin/transfer/buffering/cursor and cleanup contracts. Cross-provider casts/independent close are prohibited until qualified. IO-G09/14; source IO-D10/IO-V07 and FS-G15. |
| CPU | Guest ISA/calling convention and applicable memory-event effects retain CPU ownership; native success does not establish translated ABI correctness. | Reuse the native-service bridge, with fixtures observing x64 argument/return widths, high-bit/signed values, stack arguments, structure layouts, output faults and external effects for each API. Preserve CPU-D9 if a required instruction form expands; I/O is no exemption. IO-G10/NET-V12. | Completion/signal/wait visibility across concurrent translated code requires CPU/CONC ordering qualification. A host registry mutex or acquire/release fence alone cannot repair incompatible generated ordinary accesses. Additional guest ISA support is a separate gate. IO-G14/16. |
| ARCH | Guest-width representation is separate from wide internal resource/incarnation/extent identities and host capabilities. | Explicit x64 decoder/encoder, exact HANDLE/SOCKET sentinels, checked signedness/narrowing and legacy-token preservation. Qualify compact new codec without shrinking internal identities or exposing native pointers. IO-G02/10. | Before Windows x86 or another guest, select its namespace, ABI widths/layouts, pseudo values and error semantics. Shared mechanics cannot import Windows semantics into a Linux descriptor model. No initial task depends on a second architecture. IO-G16. |
| HOST | Concrete native mechanism/owner contracts remain distinct from guest semantics and embedding permission. | Extend Darwin ownership only for concrete file/socket acquire/release/positioned I/O/nonblocking calls. Define actual close consumption, errno capture and native borrower final use; preserve existing SIGPIPE/SIGXFSZ policy and imported shared native state. Test first native owner on Darwin; Linux model/runtime checks alone are insufficient. IO-G03/05/10. | A new host backend supplies independently qualified native capability types and semantics; no universal vtable or descriptor-int identity. VM, completion or host-wide share enforcement is required only by its named consumer. IO-G14/16. |
| BUILD | Runtime stays independent of compiler; service catalogue owns native signatures and linkable service bindings. Existing runtime/startup archive boundaries remain. | Add consumer adapters to existing targets; verify runtime-only build, static archive linkage and actual translated import. No new compilation-unit, plugin loader, service locator or runtime packaging architecture is required. | Additional compiled provider images or selected host artifacts may need explicit build/link identity later. Compilation scalability work and unrelated CI repairs do not block the architectural decision or become IO.2a implementation. IO-G16/17 where applicable. |

### Handoff closure rules

For A, the deliverable is an auditable consumer/profile proof plus tests, not a
new MEM lease invented by I/O. For B, the deliverable is a concrete MEM contract
and implementation plus mutation/reuse tests; a service-local generation check
is insufficient because mutation can occur after that check. A current
invocation ID proves neither resource identity nor persistent memory authority.

For blocking execution, acceptance of the current eventual-return profile is a
real embedding constraint. A later requirement for prompt cancellation changes
the implementation dependencies and must be stated before enabling that mode.
Moving the same native call to a worker does not establish cancellation, memory
or public-terminal safety.

Each retained operation must identify which owner receives its obligations
before the initiating frame can disappear. Close/removal may stop new
admission, but current operation settlement cannot depend on looking up a
retired number, executing a forbidden callback or holding a descriptor whose
owner has already closed it. All affected budgets remain charged through actual
settlement.

## Maintainer decision register

Every row is **pending acceptance**. Each contains a recommended selection;
approval does not claim the listed production gates have passed. Rejected
alternatives remain rejected/deferred unless a later, named requirement justifies
reopening the owning decision. The canonical IO-A entries remain authoritative.

| Review choice | Recommended selection and reason | Acceptance and qualification consequence |
| --- | --- | --- |
| MD01 — Namespace representation and budgets | Accept IO-A02/03: distinct ordinary HANDLE/SOCKET tables using the proposed positive 31-bit encoding with 17 generation bits, 12 slot bits and 2 tag bits; initial 4,096 ordinary slots and 1,024 socket slots. Preserve legacy standard tokens. This permits compact indexed typed lookup and finite issuance without a universal namespace. | Approve the chosen limits as milestone policy, not Windows maxima or public bit ABI. IO-G02 qualifies exact tags, zero/high-bit/sentinel behavior, finite generations, cross-namespace rejection and exhaustion. |
| MD02 — Small filesystem profile | Accept IO-A11/12/13: local case-insensitive APFS, explicit mapped drive-absolute bounded ASCII paths, ordinary regular files and OPEN_EXISTING first; CREATE_NEW follows. This creates one useful file consumer without silently promising full path or destructive-open compatibility. | IO-G06/07/08/10. Unicode/other path classes remain retained milestones; existing-object truncation/open-always/replacement wait for their additional ordering/effect gates. |
| MD03 — Initial synchronous blocking contract | Accept IO-A08 with native local-file calls on the initiating managed carrier, no hard latency/cancellation guarantee, and close BUSY until run settlement. Regular files and metadata can block. | IO-G04/05 must prove A, owner lifetime and no broad lock across native calls. Embedders requiring interruptible service wait for the exact EXEC/CONC extension; no hidden worker pool. |
| MD04 — Sharing actor scope and imports | Accept IO-A12/15/19: explicit cooperative FS domains across participating occurrences, bidirectional sharing from first open, preserved captured-stream contracts and conservative overlap/import exclusions. Unrelated host processes are outside Windows-share enforcement. | IO-G07/08 and FS-G04/15. Neither root mappings nor a common native namespace is a sandbox. Broader imports require supplied sharing/origin/alias provenance and policy, not guessed rights. |
| MD05 — Cursor authority | Accept IO-A14: private ordinary opens own explicit 64-bit compatibility cursor with positioned native I/O; duplicates share it, independent opens do not. Existing captured streams retain native open-description position. | IO-G07/10. Do not introduce two authoritative cursors or a second close owner when provider buffers join. Imported aliases cannot silently enter the private-cursor profile. |
| MD06 — Acquisition and cleanup composition | Accept IO-A04/05/06/07: scoped move-only publication reservation, operation-specific grant and separate live/pending/native obligations. Pending publication orders with last-close/cutoff; storage alone cannot resurrect state. | IO-G03, IO-I14/I15. File, socket, import and native close consumption remain family-specific. No generic close policy or mandatory asynchronous record. |
| MD07 — Memory policy and staging | Accept IO-A09: A plus owned bounded staging for first consumers; use actual MEM checked access. B is required only when A cannot be proved. Select unsupported overlap restrictions before native effects and preserve independent output authority. | IO-G04/10. Output realization can still fail after native progress. Do not claim staging or single guest execution makes copyback infallible. |
| MD08 — Winsock startup/error ownership | Accept IO-A16: occurrence startup balance and epoch with RTP provider identity; use the existing guest-thread last-error cell for the selected WSA/Win32 aliasing profile. Final cleanup retires sockets from that epoch; fresh startup cannot revive them. | IO-G09/NET-V08. Qualify selected version/WSADATA, unmatched/final cleanup, restart, thread/occurrence isolation and setter/preservation rules. Logical error domains remain distinct despite storage aliasing. |
| MD09 — First TCP/readiness boundary | Accept IO-A17/18: IPv4 nonblocking TCP, explicit guest FIONBIO before transport operations, bounded zero-time select, selected options and endpoint queries. Connection attempt state lives with the socket; SO_ERROR consumption is retained once. | IO-G10/11. Keep initial select set-membership restrictions, including only the qualified pending-connect write/exception combination; broader cross-set cardinality stays gated. SO_KEEPALIVE initially admits its default getter only, not setter/enabled-getter semantics. |
| MD10 — UDP sequencing | Accept a separate controlled-peer unconnected UDP milestone after initial TCP work. Native TCP progress and a UDP echo do not establish datagram truncation/error compatibility. | IO-G13 preserves **NET-V14** for ICMP/asynchronous errors, consumption/readiness and post-error usability, plus NET-V04 for zero/truncated datagrams and independent source-address output. |
| MD11 — Unsupported profiles, native errors and external effects | Accept IO-A20: preserve native outcome/effect facts in a scoped value; translate per API/family/mode/state. Unsupported profile, host-policy rejection, MEM/EXEC failure, exhaustion and internal defects retain their defined channels instead of one errno map. | IO-G10. Exact observable status/error/output order requires the consumer's evidence. Late faults cannot justify replay, unlink-to-erase-creation, loss of committed counts or fabricated success. |
| MD12 — Public terminal guarantee | Accept IO-A22: all Forge-owned native, provider and notification obligations settle before public EXITED/FAULTED return; no guest execution after the internal terminal cutoff. | IO-G05/14. Reject detached post-terminal work in this architecture. Any later externally visible relaxation requires explicit EXEC/RTP/embedding acceptance, not a private cleanup shortcut. |
| MD13 — Common infrastructure and future targets | Accept IO-A23/24: only concrete binding/reservation/grant/native-owner needs now; keep FS domain and socket state family-owned. Share width-independent mechanics without universal dispatch or new targets. | IO-G16/17. Measure lookup, allocations, staging, reference/lock costs and retirement with actual consumers; architecture alone establishes no performance improvement. |

The register contains no authorization to implement an excluded profile. A
maintainer may approve the recommended architecture while retaining every
production verification gate. IO.2b should derive its first bounded consumer
tasks from these accepted choices and their actual prerequisites, without
turning deferred mechanisms into mandatory up-front infrastructure.
