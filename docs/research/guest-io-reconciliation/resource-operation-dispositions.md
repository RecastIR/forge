# Resource and operation research dispositions

## Status and source scope

**IO.2a recommendation; pending maintainer acceptance.** This inventory is a
traceability companion to the [canonical guest I/O architecture](../../guest-io-architecture.md),
not a second runtime specification. A disposition selects the recommended
architectural treatment; it does not declare that implementation or verification
is complete. All new decisions remain proposed until this PR is approved.

The reconciliation baseline is
`d506ded76d20c8575bbf78373a9eb147659e0770`. Source packages inspected:

| Package | Reviewed source and merge identity | Applicability at reconciliation baseline |
| --- | --- | --- |
| IO.1a / IO.1a.1, PR #61 | Reviewed head `3efe5e9267f9e5207387f4faa869dd0e9e51936e`; merged as `2f27727a35f56a1d9977e38c3af7a4a58bffe594` | Report and entire qualification directory are byte-identical to the reviewed head. Original production audit remains `9f19919e39b1c236339aaa8182a42477f34cd2a6`. |
| IO.1b / IO.1b.1, PR #64 | Reviewed checkpoint `4b34481cb6ade9bbe7697699ddb8a7e92b913b98`; later integration head `b9b3afd91607ce2b1d7a911dd2823c32d5a0cb8f`; merged as `3ffe6a11a83e39018089deffb89769ef93601ea8` | Report and entire qualification directory are byte-identical to the requested reviewed checkpoint. Original production audit remains `2f27727a35f56a1d9977e38c3af7a4a58bffe594`. |

Source ledgers:
[IO.1a decisions](../guest-resource-architecture.md#12-proposed-architectural-decision-ledger),
[invariants](../guest-resource-architecture.md#13-minimum-invariants-for-review),
[risks and gates](../guest-resource-architecture.md#14-risk-register-and-unresolved-obligations),
[IO.1b decisions](../guest-io-execution-architecture.md#10-proposed-decisions-and-alternatives),
[invariants](../guest-io-execution-architecture.md#9-proposed-invariant-ledger-and-io1a-reconciliation),
[risks and gates](../guest-io-execution-architecture.md#11-risk-register-and-unresolved-verification).
The exact historical reports, receipts, producer inventories, predicates and
review corrections remain unchanged.

The tables contain one row for each original numbered item: **16 IO-D, 15 IO-I,
13 IO-V, 13 IO-K, 12 IO-ED, 16 IO-EI, 14 IO-EV and 12 IO-EK: 111 items**.
Unnumbered alternatives and material handoff choices follow separately. Repeated
source IDs in that final discussion are references, not additional decisions.

`Adopt`, `Refine`, `Consolidate`, `Defer`, `Reject`, `External dependency` and
`Requires maintainer decision` have the meanings in the task. A deferred
consumer still owes its invariant when implemented. An external dependency
identifies the authority whose contract must be consumed or qualified, rather
than granting IO permission to change it. Unless explicitly described as a
historical observation, all verification obligations below remain **open for the
production consumer**.

## IO.1a decisions

| Source | Source requirement | Disposition | Recommended composition and remaining obligation |
| --- | --- | --- | --- |
| IO-D01 | Distinct process, entry, resource, native, filesystem, backing, provider and operation identities | Consolidate | [Ownership](../../guest-io-architecture.md#ownership) names one owner per domain. Use stable owning objects before introducing numeric IDs; duplicated bindings share an open while independent opens remain distinct. Production composition still needs consumer tests. |
| IO-D02 | Separate guest encoding from internal identity; preserve the existing opaque subset | Refine | [Representations](../../guest-io-architecture.md#representations) selects a general ordinary-HANDLE codec independently of retained internal identity and preserves the legacy standard-token path. IO-V02 remains the gate for its exact widths, sentinels, high-bit treatment and conversions. |
| IO-D03 | Minimal process-owned ordinary Windows handle table; specialized families remain separate | Refine | [Representations](../../guest-io-architecture.md#representations) uses one ordinary Windows binding authority and a distinct Winsock namespace contract. Common storage algorithms are optional implementation reuse; neither CRT objects nor MEM allocations become ordinary handles. |
| IO-D04 | Guest/platform/type-owned operation authority and duplication authorization | Adopt | [Representations](../../guest-io-architecture.md#representations) stores admitted Windows grants and attributes on bindings; operation admission checks the family and requested operation. Native descriptor mode is insufficient. Future duplication flags require IO-V03 qualification. |
| IO-D05 | Separate storage, live references, pending acquisitions, cleanup and destruction | Consolidate | [Acquisition and retirement](../../guest-io-architecture.md#acquisition-and-retirement) supplies the common ownership vocabulary while each family owns semantic cleanup eligibility. Storage counts never determine new admission or resurrection; IO-V13 tests actual composition. |
| IO-D06 | Scoped borrow needs stability; escaping lookup also binds retained identity and admission | Refine | [Synchronous operations](../../guest-io-architecture.md#synchronous-operations) uses a scoped admitted resource grant; [retained operations](../../guest-io-architecture.md#retained-operations) separately owns escaping obligations. A synchronous grant need not allocate or use shared ownership. |
| IO-D07 | Reuse concrete native owners independent of guest platform | Adopt | [Infrastructure](../../guest-io-architecture.md#infrastructure) reuses existing move-only descriptor ownership where its contract fits. File/socket acquisition and explicit finishing may need bounded family helpers; standard-stream capture methods are not a universal native interface. |
| IO-D08 | Staged acquisition/publication, exactly-once settlement and preservation of committed effects | Consolidate | [Acquisition and retirement](../../guest-io-architecture.md#acquisition-and-retirement) binds target and family admission before publication; [errors and effects](../../guest-io-architecture.md#errors-and-effects) keeps external effects separate from ownership rollback. Create, accept, import and duplication retain their own effect rules. |
| IO-D09 | Order lookup/removal, target publication and cleanup separately from reclamation | Refine | [Synchronization and terminal cleanup](../../guest-io-architecture.md#synchronization-and-terminal-cleanup) selects short namespace/admission scopes plus family state synchronization. No broad lock spans blocking native work. Cross-process duplication is deferred; local acquisition/cutoff ordering is required immediately. |
| IO-D10 | Provider occurrence owns coherent CRT state; platform owns resource semantics | External dependency | [Providers and imports](../../guest-io-architecture.md#providers-and-imports) consumes RTP ownership. FILE buffering and provider descriptors refer to the authoritative platform resource rather than independently owning its raw native descriptor. General CRT transfer integration remains a named RTP consumer. |
| IO-D11 | Mapping may retain backing; AddressSpace remains the sole memory authority | External dependency | [Memory authority](../../guest-io-architecture.md#memory-authority) preserves MEM allocation/view/backing ownership. File-backed mapping stays deferred; no backing-retention or access API is inferred from existing backing records. |
| IO-D12 | Resource/process/thread retention grants no memory or execution admission | Consolidate | [Memory authority](../../guest-io-architecture.md#memory-authority) and [retained operations](../../guest-io-architecture.md#retained-operations) consume MEM and EXEC grants independently. Ordinary result publication and later guest execution are separately admitted. |
| IO-D13 | Preserve current terminal retirement; later drain phases require explicit guarantees | Adopt | [Synchronization and terminal cleanup](../../guest-io-architecture.md#synchronization-and-terminal-cleanup) keeps native safety settlement before public EXITED/FAULTED. Profiles that cannot satisfy it remain gated; retained storage or a timeout cannot authorize premature release. |
| IO-D14 | Migrate standard streams only for a real consumer; selection differs from ownership | Refine | [Providers and imports](../../guest-io-architecture.md#providers-and-imports) preserves current capture, values, signal policy, errors and cleanup. Separate standard selection from bindings when close/replacement needs it; skip a rename-only migration. Existing host integrations remain admitted. |
| IO-D15 | Guest/API owns numeric allocation/reuse; internal incarnations protect retained users | Refine | [Representations](../../guest-io-architecture.md#representations) makes internal incarnation independent of the guest value. Reuse never retargets an already admitted operation; no universal permanent stale-value rejection or Linux lowest-free policy is inferred. |
| IO-D16 | Reuse qualified mechanisms and static specialization; reject a universal manager | Adopt | [Infrastructure](../../guest-io-architecture.md#infrastructure) requires a concrete consumer for extraction. [Extensibility and performance](../../guest-io-architecture.md#extensibility-and-performance) retains direct specialization without claiming measured speed or importing an upstream object manager. |

## IO.1a invariants

| Source | Invariant retained | Disposition | Canonical placement and qualification |
| --- | --- | --- | --- |
| IO-I01 | Guest identity is not a native pointer or descriptor integer | Adopt | [Representations](../../guest-io-architecture.md#representations). Numeric coincidence is harmless; semantic dependence on a native integer is not. Test guest/native identity isolation. |
| IO-I02 | Binding entry and resource are distinct | Adopt | [Ownership](../../guest-io-architecture.md#ownership). Process and family scope interpret a binding; several entries can name one resource. |
| IO-I03 | Consuming close removes one reference; cleanup and destruction differ | Refine | [Acquisition and retirement](../../guest-io-architecture.md#acquisition-and-retirement). Each family defines consuming versus nonconsuming close and pending-acquisition effects. Do not apply file cleanup timing to sockets. |
| IO-I04 | Every native release has one authoritative owner or explicit shared contract | Adopt | [Ownership](../../guest-io-architecture.md#ownership) and [providers and imports](../../guest-io-architecture.md#providers-and-imports). Imports never silently adopt host originals; native duplicates still share native state. |
| IO-I05 | Admitted operation/acquisition remains bound to the original incarnation | Consolidate | [Synchronous operations](../../guest-io-architecture.md#synchronous-operations). A retained owner is used directly after lookup; failure never triggers lookup of a recycled guest value. |
| IO-I06 | Storage, operation authority and publication authority are independent | Consolidate | [Acquisition and retirement](../../guest-io-architecture.md#acquisition-and-retirement). A scoped operation grant cannot authorize duplication; an acquisition reservation does not grant arbitrary I/O. |
| IO-I07 | Retention grants neither MEM access nor EXEC entry | External dependency | [Memory authority](../../guest-io-architecture.md#memory-authority) and [retained operations](../../guest-io-architecture.md#retained-operations). Independent current authority is required at each actual access or delivery boundary. |
| IO-I08 | Every admitted acquisition commits or aborts once | Refine | [Acquisition and retirement](../../guest-io-architecture.md#acquisition-and-retirement). Failure settles unpublished owners and reservations, while installed-but-undisclosed handles and destructive source-close effects remain API-specific future gates. |
| IO-I09 | Native safety cleanup never needs guest execution | Consolidate | [Synchronization and terminal cleanup](../../guest-io-architecture.md#synchronization-and-terminal-cleanup). Guest/provider effectful cleanup is separate from mandatory native settlement. |
| IO-I10 | Shared state has one authoritative owner/domain | Adopt | [Ownership](../../guest-io-architecture.md#ownership). Derived indexes and provider aliases do not independently close native resources or establish competing cursors. |
| IO-I11 | Preserve host ownership and admitted native alias assumptions | Adopt | [Providers and imports](../../guest-io-architecture.md#providers-and-imports). Descriptor duplication separates close ownership, not position/status flags or external actors. |
| IO-I12 | Guest ABI width does not prescribe internal identity width | Adopt | [Representations](../../guest-io-architecture.md#representations). Checked ABI adaptation remains necessary; internal wide identity is not x86-32 support. |
| IO-I13 | Cleanup, waits, shutdown and errors remain family-specific | Adopt | [Acquisition and retirement](../../guest-io-architecture.md#acquisition-and-retirement), [filesystem](../../guest-io-architecture.md#filesystem) and [networking](../../guest-io-architecture.md#networking). Native destruction does not define guest close semantics. |
| IO-I14 | Bind incarnation and required admission before leaving lookup exclusion | Adopt | [Synchronization and terminal cleanup](../../guest-io-architecture.md#synchronization-and-terminal-cleanup). This is an immediate first-consumer requirement, even with one guest thread; a later generation check cannot undo a wrong-object effect. |
| IO-I15 | Publication and semantic retirement have one coherent ordering | Adopt | [Acquisition and retirement](../../guest-io-architecture.md#acquisition-and-retirement). Protect eligible publication with explicit pending authority or reject it under the same retirement ordering. Storage retention alone never reopens admission. |

## IO.1b decisions

| Source | Source requirement | Disposition | Recommended composition and remaining obligation |
| --- | --- | --- | --- |
| IO-ED01 | Independently owned operation state only when obligations escape the call | Refine | [Synchronous operations](../../guest-io-architecture.md#synchronous-operations) keeps local state on the initiating invocation. [Retained operations](../../guest-io-architecture.md#retained-operations) introduces an owned record with the first escaping native, memory or notification obligation, not every socket connection attempt. |
| IO-ED02 | Separate native execution, cancellation, publication, notification and retirement | Adopt | [Retained operations](../../guest-io-architecture.md#retained-operations) explicitly preserves all six dimensions, including native ownership. A synchronous terminal result may be local; notification cardinality is not an ownership-settlement count. |
| IO-ED03 | Useful synchronous file/socket route independent of async machinery | Adopt | [Synchronous operations](../../guest-io-architecture.md#synchronous-operations). No mandatory registry, queue, heap record or worker pool. Blocking regular-file work still needs the selected EXEC and MEM profile. |
| IO-ED04 | Select memory strategy per operation under MEM | Refine | [Memory authority](../../guest-io-architecture.md#memory-authority) selects bounded staging and the explicit whole-call or original-binding contract for initial consumers. Existing checked copies are reused; a retained/direct access grant is not assumed. |
| IO-ED05 | Concrete Darwin execution strategies can differ by family | Adopt | [Infrastructure](../../guest-io-architecture.md#infrastructure). Direct file calls and nonblocking sockets have immediate consumers; AIO, Dispatch I/O and workers remain deferred until a named profile needs their independently qualified final-use contract. |
| IO-ED06 | Completion context exists before submission; terminal settlement occurs once | Defer | [Retained operations](../../guest-io-architecture.md#retained-operations) preserves this mandatory future rule. Initial synchronous calls have no callback submission; implement context/terminal-claim machinery with the first actual retained consumer. |
| IO-ED07 | Windows cancellation selectors and notification policy are explicit | Defer | [Retained operations](../../guest-io-architecture.md#retained-operations). IOCP/APC/event consumers keep their own routing, suppression and cardinality; these are not prerequisites for synchronous files or nonblocking TCP. |
| IO-ED08 | Bound records, retained bytes, queues and post-cancel obligations | Refine | [Infrastructure](../../guest-io-architecture.md#infrastructure) reserves the initial binding/native-owner/staging budgets now. Retained queue and cleanup-capacity budgets arrive with escaping consumers; cancellation never releases quota before actual ownership ends. |
| IO-ED09 | Preserve current public terminal cleanup guarantee | Adopt | [Synchronization and terminal cleanup](../../guest-io-architecture.md#synchronization-and-terminal-cleanup). Do not adopt IO.1b's optional detached-retirement alternative; any future change needs EXEC/RTP/embedding review. |
| IO-ED10 | Guest completion entry belongs to EXEC; waits/order belong to CONC | External dependency | [Retained operations](../../guest-io-architecture.md#retained-operations). A native callback has no implicit guest execution rights. Future waits require atomic observe/register and one winner for signal/timeout/cutoff. |
| IO-ED11 | Separate native, logical-model and production regression evidence | Adopt | [Verification gates](../../guest-io-architecture.md#verification-gates). Historical model traces test bounded designs; native API captures and production integration require different evidence. |
| IO-ED12 | Compose consumers before extracting common infrastructure | Consolidate | [Infrastructure](../../guest-io-architecture.md#infrastructure), with IO-D16. Introduce only the bounded binding/admission/ownership necessities; defer notification, worker and universal operation abstractions. |

## IO.1b invariants

| Source | Invariant retained | Disposition | Canonical placement and qualification |
| --- | --- | --- | --- |
| IO-EI01 | Resource and operation identity survive reusable integer changes | Consolidate | [Synchronous operations](../../guest-io-architecture.md#synchronous-operations) and [retained operations](../../guest-io-architecture.md#retained-operations), with IO-I05/I14. Native events must not resolve a replacement fd/handle. |
| IO-EI02 | Submission and terminal obligations settle once | Adopt | [Retained operations](../../guest-io-architecture.md#retained-operations). Inline, rejected, duplicate and delayed completion paths require real consumer tests; the model is insufficient. |
| IO-EI03 | Backing lifetime never substitutes for actual MEM access authority | External dependency | [Memory authority](../../guest-io-architecture.md#memory-authority). Applies to staged copyback and each later write chunk as well as direct native access. |
| IO-EI04 | Publication never targets a superseded memory or operation binding | Adopt | [Memory authority](../../guest-io-architecture.md#memory-authority). Every independent output has its own original binding; arbitrary unannounced in-place object-lifetime misuse is not claimed detectable. |
| IO-EI05 | No continuation/callback enters after EXEC cutoff | External dependency | [Retained operations](../../guest-io-architecture.md#retained-operations). Suppress or settle obsolete delivery without executing the guest; retained process storage grants nothing. |
| IO-EI06 | Native owners and context survive every borrower, including callback return | Adopt | [Acquisition and retirement](../../guest-io-architecture.md#acquisition-and-retirement) and [retained operations](../../guest-io-architecture.md#retained-operations). A terminal-status write can precede final native access; qualify the concrete host mechanism. |
| IO-EI07 | Cancellation/publication failure preserves progress and external effects | Consolidate | [Errors and effects](../../guest-io-architecture.md#errors-and-effects), with IO-I08 and IO-D08. Count and effect validity remain API-specific; neither undo nor replay follows from later faults. |
| IO-EI08 | Cancellation acknowledgement is not terminal completion | Adopt | [Retained operations](../../guest-io-architecture.md#retained-operations). Retain resources and charges until actual terminal/final-use acknowledgement, including cancellation failure or no match. |
| IO-EI09 | Guest/API policy defines notification cardinality, order and target | Adopt | [Retained operations](../../guest-io-architecture.md#retained-operations). Deferred carriers must preserve this boundary; no common one-notification or publication-before-delivery rule. |
| IO-EI10 | Every pending obligation has an owner and finite reservation | Refine | [Infrastructure](../../guest-io-architecture.md#infrastructure). Scoped initial acquisition/staging ownership is enough; future queues and post-cancel retention require separate charged budgets. |
| IO-EI11 | Completion and retirement never await each other's held locks or closed routes | Adopt | [Synchronization and terminal cleanup](../../guest-io-architecture.md#synchronization-and-terminal-cleanup). Family drain cannot need a retired numeric binding or forbidden callback. Logical serial traces do not prove progress. |
| IO-EI12 | Mandatory native cleanup is independent of guest execution | Consolidate | [Synchronization and terminal cleanup](../../guest-io-architecture.md#synchronization-and-terminal-cleanup), with IO-I09. Preserve mandatory cleanup on fault, unsupported and runtime-failure paths. |
| IO-EI13 | Admission precedes lookup escape and possible native completion | Consolidate | [Acquisition and retirement](../../guest-io-architecture.md#acquisition-and-retirement), with IO-I14/I15. Future callback context must be owned before submission can complete inline. |
| IO-EI14 | Preserve error domain and capture timing | Adopt | [Errors and effects](../../guest-io-architecture.md#errors-and-effects). Capture native results before cleanup changes errno; translate in the guest API/family adapter. Ownership defects are not guest success. |
| IO-EI15 | Heavy state releases after native/publication borrowers settle and delivery transfers | Defer | [Retained operations](../../guest-io-architecture.md#retained-operations). A future carrier may own a smaller delivery record only through an explicit transfer with target and budget; no carrier is introduced now. |
| IO-EI16 | No broad registry lock across native block, guest callback or completion wait | Adopt | [Synchronization and terminal cleanup](../../guest-io-architecture.md#synchronization-and-terminal-cleanup). A narrow file cursor protocol may serialize its operation; it must not depend on re-entry or a drain path needing that lock. |

## Verification gates retained from IO.1a

The disposition below applies to the obligation. Historical evidence scope is
reported separately; **none of these rows certifies a new production API**.

| Source | Required verification | Disposition | Earliest consumer and remaining status |
| --- | --- | --- | --- |
| IO-V01 | Exact native OS/toolchain/profile/source and actual IO-R outcome | Adopt | [Verification gates](../../guest-io-architecture.md#verification-gates). Retain existing qualified Windows/Darwin observations and original failed attempts; later consumer evidence must identify its own execution. No native recapture follows merely from IO.2a. |
| IO-V02 | General handle encoding, pseudo/sentinel rules, width, reuse, limits and scope | Refine | [Representations](../../guest-io-architecture.md#representations). Open before first general binding admission; narrower unsupported conversions remain explicit. Legacy standard tokens do not qualify the general codec. |
| IO-V03 | Close/duplicate errors, protection, CLOSE_SOURCE and undisclosed-target effects | Defer | [Acquisition and retirement](../../guest-io-architecture.md#acquisition-and-retirement). Ordinary consuming-close correctness is immediate; advanced duplication/protected-close flags are gated individually. Do not infer their native fault order from IO-R14 or the reservation model. |
| IO-V04 | Native close-error ownership, cancellation failures and terminal drain | Refine | [Synchronization and terminal cleanup](../../guest-io-architecture.md#synchronization-and-terminal-cleanup). Explicit native release ownership is immediate. Fallible guest-close reporting and cancellable/retained profiles need their additional family evidence before admission. |
| IO-V05 | Filesystem identity, access, sharing, delete/reopen | Consolidate | [Filesystem](../../guest-io-architecture.md#filesystem) and FS-G ledger. Apply the ordinary-file identity/access/sharing subset to first opens; deletion and broader reopen cases remain named later gates. FS.1 reference/model results do not certify Forge integration. |
| IO-V06 | Socket duplication, shutdown, overlapped completion/cancel and concurrency | Consolidate | [Networking](../../guest-io-architecture.md#networking) and NET-V ledger. Shutdown/close subset gates first TCP; duplicated sockets, overlapped operations and concurrent calls remain deferred. |
| IO-V07 | Exact CRT profile, fd/FILE transfer failures and occurrence isolation | External dependency | [Providers and imports](../../guest-io-architecture.md#providers-and-imports). RTP must qualify general descriptors/FILE transfer. Existing legacy standard-stream behavior is preserved independently of UCRT observations. |
| IO-V08 | Mapping/section/backing aliasing, deletion and cache effects | Defer | [Memory authority](../../guest-io-architecture.md#memory-authority). File-backed memory is a named MEM/filesystem consumer; no mapped-file prerequisite for first ordinary files. |
| IO-V09 | Concurrent lookup/close, waits, abandonment and cross-process ownership | External dependency | [Synchronization and terminal cleanup](../../guest-io-architecture.md#synchronization-and-terminal-cleanup). Initial metadata ordering is implemented/qualified locally. General guest concurrency, waitable ownership and interprocess operations remain CONC/EXEC gates. |
| IO-V10 | Representation/allocation/lookup cost under representative load | Defer | [Extensibility and performance](../../guest-io-architecture.md#extensibility-and-performance). Measure real consumers before performance-driven refcount/RCU/layout changes; architecture makes no improvement claim. |
| IO-V11 | Borrow/duplicate/transfer imports and shared native state | Refine | [Providers and imports](../../guest-io-architecture.md#providers-and-imports). Preserve established standard captures. Arbitrary new file/socket import profiles remain excluded pending semantic admission, external-alias and failure-transfer qualification. |
| IO-V12 | Inheritance, names, interprocess authorization and lock order | Defer | [Representations](../../guest-io-architecture.md#representations). Required before those particular APIs; not an ordinary local-file dependency. |
| IO-V13 | Production acquisition/retirement, cutoff, abandonment and exactly-once cleanup | Adopt | [Acquisition and retirement](../../guest-io-architecture.md#acquisition-and-retirement). Open for first published owned resources; source-close/pending-duplication races are added when duplication is admitted. Existing bounded model establishes only its specified schedules. |

## Verification gates retained from IO.1b

| Source | Required verification | Disposition | Earliest consumer and remaining status |
| --- | --- | --- | --- |
| IO-EV01 | File read/write/seek/close, access, EOF, offset, errors and fault order | Refine | [Synchronous operations](../../guest-io-architecture.md#synchronous-operations) and [filesystem](../../guest-io-architecture.md#filesystem). Qualify each selected first-file subcase with Windows reference plus translated Forge observations; gate seek/write expansion separately if the first consumer is read-only. |
| IO-EV02 | MEM original-binding access/retention, revocation and stack lifetime | External dependency | [Memory authority](../../guest-io-architecture.md#memory-authority). First synchronous consumers must prove approach A or obtain B; external retained/direct buffers require a later explicit MEM contract. Existing BackingId and checked copies do not supply B. |
| IO-EV03 | IOCP result timing, warnings/errors and suppression | Defer | [Retained operations](../../guest-io-architecture.md#retained-operations). Require a targeted native trace for the selected carrier before implementation; event-only fields and immediate packet observations cannot establish all timings. |
| IO-EV04 | APC/Ex delivery, callback ABI, thread exit and reentrancy | Defer | [Retained operations](../../guest-io-architecture.md#retained-operations). EXEC and CPU qualification precedes the carrier; synchronous files/TCP are independent. |
| IO-EV05 | Thread-scoped and cross-thread cancellation; driver failures | Defer | [Retained operations](../../guest-io-architecture.md#retained-operations). Retain native buffers until terminal in every selected cancellation profile. Pipe CancelIoEx observations do not qualify CancelSynchronousIo or other families. |
| IO-EV06 | Socket connect/accept/transfers/shutdown/close and duplicate/pending state | Consolidate | [Networking](../../guest-io-architecture.md#networking). NET-V gates specialize the initial TCP/accept scope. Duplicate selection state and pending writes remain separate extensions. |
| IO-EV07 | Native AIO/Dispatch submission, repeated callbacks, stop/drain and limits | Defer | [Retained operations](../../guest-io-architecture.md#retained-operations). No backend selected without a concrete consumer and target Darwin observations; source reading does not resolve all SDK/kernel differences. |
| IO-EV08 | Real event registration, lost wakeups and timeout/signal/cutoff races | External dependency | [Synchronization and terminal cleanup](../../guest-io-architecture.md#synchronization-and-terminal-cleanup). CONC/EXEC own a future wait contract; zero-time socket readiness does not introduce a registered guest wait. |
| IO-EV09 | Public terminal return with surviving native state, unload and diagnostics | Defer | [Synchronization and terminal cleanup](../../guest-io-architecture.md#synchronization-and-terminal-cleanup). Existing full cleanup boundary is preserved. Any detached-retirement change needs a new EXEC/RTP/embedding acceptance; current profiles must drain or remain unsupported. |
| IO-EV10 | Actual synchronization, weak ordering and compiler representation | External dependency | [Synchronization and terminal cleanup](../../guest-io-architecture.md#synchronization-and-terminal-cleanup). Consumer-local host synchronization is immediate; cross-completion-thread guest memory needs CPU/MEM/CONC qualification. A serial logical model proves neither. |
| IO-EV11 | Saturation, uncancelable work and finite retention/progress | Refine | [Infrastructure](../../guest-io-architecture.md#infrastructure). Initial resources/staging need bounded admission and failure tests. Retained operations add pending-byte/queue/drain tests; a worker cap or watchdog never proves cancellation or safe early release. |
| IO-EV12 | Invalid guest lifetimes, metadata reuse and partial publication faults | Refine | [Memory authority](../../guest-io-architecture.md#memory-authority). Initial files/sockets qualify independent outputs, stack safety, overlaps and late faults. OVERLAPPED lifetime/reuse gates wait for that consumer; no universal misuse detection is promised. |
| IO-EV13 | Allocation, reference, copy, queue and transfer costs | Defer | [Extensibility and performance](../../guest-io-architecture.md#extensibility-and-performance). Real workload measurements follow correct consumers; no architecture-only performance ranking. |
| IO-EV14 | Additional guest platform/ABI behavior | Defer | [Extensibility and performance](../../guest-io-architecture.md#extensibility-and-performance). Stress cases constrain boundaries but authorize no Linux or x86-32 implementation. |

## Risk dispositions

Risk mitigation is a required architectural or verification obligation, not a
claim that risk has been eliminated. Implementation-related closure remains
with the gate named in the row and the canonical verification ledger.

| Source | Failure being prevented | Disposition | Mitigation owner and closure obligation |
| --- | --- | --- | --- |
| IO-K01 | General Windows values accidentally depend on bit 63 | Refine | [Representations](../../guest-io-architecture.md#representations); IO-V02. Preserve the legacy path explicitly and qualify the general codec independently. |
| IO-K02 | Retention delays cleanup forever or allows semantic resurrection | Consolidate | [Acquisition and retirement](../../guest-io-architecture.md#acquisition-and-retirement); IO-I15/IO-V13. A bounded reservation settles once; no storage-only publication. |
| IO-K03 | Reused raw fd/handle redirects already admitted use | Adopt | [Synchronous operations](../../guest-io-architecture.md#synchronous-operations); IO-I14/IO-V09. Bind the original owner under lookup exclusion, then use it directly. |
| IO-K04 | Native duplicate changes host-owned state or double closes | Refine | [Providers and imports](../../guest-io-architecture.md#providers-and-imports); IO-V11. Declare alias assumptions and singular close ownership; arbitrary imports remain gated. |
| IO-K05 | Completion targets retired memory or execution | External dependency | [Memory authority](../../guest-io-architecture.md#memory-authority); IO-EV02/12 and EXEC cutoff. Resource lifetime cannot substitute for either authority. |
| IO-K06 | Rollback erases external effects or destructive-close behavior | Adopt | [Errors and effects](../../guest-io-architecture.md#errors-and-effects); IO-V03. Preserve scoped native progress and qualifying API effects, including failure paths. |
| IO-K07 | Equal path/native identity collapses independent file opens | Consolidate | [Filesystem](../../guest-io-architecture.md#filesystem); FS gates. Separate filesystem object incarnation, open instance and guest handle. |
| IO-K08 | Provider fd identity crosses occurrence or duplicates native close ownership | External dependency | [Providers and imports](../../guest-io-architecture.md#providers-and-imports); IO-V07 and RTP. Provider ownership transfer is explicit; no raw-descriptor escape. |
| IO-K09 | Broad lock or pending reservation creates circular retirement wait | Adopt | [Synchronization and terminal cleanup](../../guest-io-architecture.md#synchronization-and-terminal-cleanup); IO-V13/IO-EV10/11. No wait through a lock or admission route needed by settlement. |
| IO-K10 | Exhaustion leaks partial or unpublished acquisitions | Adopt | [Acquisition and retirement](../../guest-io-architecture.md#acquisition-and-retirement); IO-V13. Reserve capacity before effects where possible; failure injection checks each remaining native/publication boundary. |
| IO-K11 | Windows handle/cleanup policy becomes universal guest infrastructure | Adopt | [Infrastructure](../../guest-io-architecture.md#infrastructure). Windows codecs/grants remain platform-owned; a reusable table algorithm carries no mandatory Windows semantics. |
| IO-K12 | Native/model success is called production support | Adopt | [Verification gates](../../guest-io-architecture.md#verification-gates). Distinguish inspected source, native profile, serial model and translated consumer evidence in every claim. |
| IO-K13 | Consistent hashes/receipts conceal semantic contradictions | Adopt | [Verification gates](../../guest-io-architecture.md#verification-gates). Preserve IO.1a.1 scenario-specific typed predicates and coordinated controls; missing original observability remains missing. |
| IO-EK01 | Native borrower outlives context, buffer, descriptor or code | Adopt | [Retained operations](../../guest-io-architecture.md#retained-operations); IO-EI06. Retain each actual owner through final native use; initial calls settle before returning. |
| IO-EK02 | Delayed work is retargeted by handle/fd/VA/operation reuse | Consolidate | [Memory authority](../../guest-io-architecture.md#memory-authority) and [retained operations](../../guest-io-architecture.md#retained-operations); IO-EI01/04. Operation metadata identity is distinct from its address. |
| IO-EK03 | Retained context bypasses terminal cutoff | External dependency | [Retained operations](../../guest-io-architecture.md#retained-operations); EXEC admission. Suppressed delivery still owns native cleanup obligations. |
| IO-EK04 | Accepted cancellation frees still-live native state | Adopt | [Retained operations](../../guest-io-architecture.md#retained-operations); IO-EI08/IO-EV05. Actual terminal and final-use acknowledgement control release. |
| IO-EK05 | Late publication fault drops or repeats an external effect | Consolidate | [Errors and effects](../../guest-io-architecture.md#errors-and-effects); IO-EI07. Capture outcomes locally for synchronous calls; no mandatory persistent journal. |
| IO-EK06 | Close/drain needs a held lock or already stopped carrier | Adopt | [Synchronization and terminal cleanup](../../guest-io-architecture.md#synchronization-and-terminal-cleanup); IO-EI11/16. Cleanup has an independent progress path, with no guest callback dependency. |
| IO-EK07 | Uncancelable work or undelivered notification grows without bound | Refine | [Infrastructure](../../guest-io-architecture.md#infrastructure); IO-EV11. Charge retention until actual release; gate profiles without an accepted terminal/drain contract. |
| IO-EK08 | One generic completion rule flattens IOCP/event/APC semantics | Defer | [Retained operations](../../guest-io-architecture.md#retained-operations); IO-EV03/04. Future carriers must qualify cardinality, timing, suppression and guest route separately. |
| IO-EK09 | Native/direct access violates revocation or the guest memory model | External dependency | [Memory authority](../../guest-io-architecture.md#memory-authority); MEM/CPU/CONC. Default initial staging avoids a long native guest-pointer borrow but does not itself authorize copyback. |
| IO-EK10 | Readiness or progress callback is mistaken for terminal I/O | Adopt | [Networking](../../guest-io-architecture.md#networking) and [retained operations](../../guest-io-architecture.md#retained-operations). A syscall determines actual progress; future host adapters define their terminal/final-callback boundary. |
| IO-EK11 | Provider flush/close loses effects or duplicates ownership | External dependency | [Providers and imports](../../guest-io-architecture.md#providers-and-imports); RTP. Guest cleanup, host-only finishing and native release are separately ordered; finishing retains the endpoint it uses. |
| IO-EK12 | Valid evidence hashes hide wrong semantics or platform claims | Adopt | [Verification gates](../../guest-io-architecture.md#verification-gates). Preserve IO.1b.1 historical predicate/producer checks, trace binding, failed captures and coordinated controls. |

## Unnumbered alternatives and handoff questions

These rows close the material choices outside the numbered ledgers. The linked
canonical sections own their full recommendations; this inventory does not
create additional production contracts.

| Source selector | Disposition | Recommended selection or retained question |
| --- | --- | --- |
| IO.1a §11, independent per-family ordinary-handle registries | Reject | [Representations](../../guest-io-architecture.md#representations): one ordinary Windows binding authority avoids duplicated ordinary close/lookup rules. Distinct SOCKET/provider namespaces remain legitimate family semantics. |
| IO.1a §11, common typed table as the entire architecture | Refine | [Ownership](../../guest-io-architecture.md#ownership): the table owns entries, not filesystem sharing, native transport, MEM, EXEC or provider state. Family composition remains necessary. |
| IO.1a §11, general Windows object manager/compatibility server | Reject | [Infrastructure](../../guest-io-architecture.md#infrastructure): no named initial consumer requires a universal object hierarchy, global authority or broker. |
| IO.1a §11, composed minimum | Adopt | [Infrastructure](../../guest-io-architecture.md#infrastructure): bounded bindings, concrete owners and scoped admission before retained-operation machinery. |
| IO.1a §5.3, serialized duplication versus pending reservation versus conditional publication | Refine | [Acquisition and retirement](../../guest-io-architecture.md#acquisition-and-retirement): scoped acquisition obligations and an ordered publication/retirement decision are the common contract. Family/source/target state supplies the exact admission; do not hold registry locks during native acquisition. |
| IO.1a §5.3, DUPLICATE_CLOSE_SOURCE and installed-but-undisclosed target | Defer | [Acquisition and retirement](../../guest-io-architecture.md#acquisition-and-retirement): preserve both distinct external/API effects and IO-V03. The first same-open duplication profile need not admit these flags or cross-process behavior. |
| IO.1a §5.4/§6, native close errors and nonconsuming guest failure | Refine | [Acquisition and retirement](../../guest-io-architecture.md#acquisition-and-retirement): family policy decides consumption, explicit finishing captures reportable errors, and the native owner settles once. Ambiguous native close is never retried by recycled integer; positive linger remains gated. |
| IO.1a §8, borrowed OS handle versus fd/FILE transfer | External dependency | [Providers and imports](../../guest-io-architecture.md#providers-and-imports): RTP selects the exact runtime profile and transfer point. The historical UCRT fixture does not redefine Forge's legacy MSVCRT state. |
| IO.1a §15, historical IO.2a standard-resource implementation slice | Reject | Superseded by this task's architectural-reconciliation scope. [Infrastructure](../../guest-io-architecture.md#infrastructure) keeps standard integration as an IO.2b planning input; this PR implements no binding table or standard-resource refactor. |
| IO.1b §5.1/§10, universal staging versus zero-copy versus mapping pins | Reject | [Memory authority](../../guest-io-architecture.md#memory-authority): choose per operand/profile. Initial bounded staging is a concrete consumer decision, not a universal rule; native direct or retained access needs additional MEM authority. |
| IO.1b §5.4, approach A or B for synchronous deferred operands | Refine | [Memory authority](../../guest-io-architecture.md#memory-authority): select verified whole-call exclusion for the narrow first profile, with B an explicit MEM dependency if exclusion cannot be established. Neither a RUNNING pin nor a fresh numeric range check suffices. |
| IO.1b §13, source snapshot timing and chunking | Refine | [Memory authority](../../guest-io-architecture.md#memory-authority): snapshot the complete new ordinary-file request, bounded to 64 KiB, before native progress; later native writes use staged suffixes. Preserve the existing standard-output 16 KiB guest-chunk policy. Broader requests and chunk timing remain gated. |
| IO.1b §13, independent count/metadata authority and overlap | Refine | [Memory authority](../../guest-io-architecture.md#memory-authority): preserve API-specific initialization/output order; reject unqualified overlap before native effects. The model's paired publication is not a Windows atomic-output contract. |
| IO.1b §13, cursor and blocking lock scope | Consolidate | [Filesystem](../../guest-io-architecture.md#filesystem) and [synchronous operations](../../guest-io-architecture.md#synchronous-operations): explicit checked cursor with positioned I/O for new owned opens; captured streams retain native open-description position. Broad registry/MEM locks end before native work; per-open serialization has its own progress obligation. |
| IO.1b §7.3, detached native retirement after public result | Defer | [Synchronization and terminal cleanup](../../guest-io-architecture.md#synchronization-and-terminal-cleanup): preserve current public terminal guarantee. A future exception needs an independently accepted EXEC/RTP/embedding contract, never a silent IO convenience. |
| IO.1b §6/§10, one universal worker pool/event loop | Reject | [Infrastructure](../../guest-io-architecture.md#infrastructure): synchronous file calls and nonblocking TCP do not need one; later host strategies are family-specific and separately qualified. |
| IO.1b §10, handle/fd/VA/OVERLAPPED as operation identity | Reject | [Retained operations](../../guest-io-architecture.md#retained-operations): use owned operation identity when obligations escape; guest selectors remain API keys without native-lifetime authority. |
| IO.1b §10, cancel/close means immediate free | Reject | [Retained operations](../../guest-io-architecture.md#retained-operations): actual final native use controls reclamation, independent of cancellation acknowledgement and guest-binding retirement. |
| IO.1b §10, one completion bit/exactly-one callback | Reject | [Retained operations](../../guest-io-architecture.md#retained-operations): six independent dimensions and carrier-specific cardinality remain mandatory. |
| IO.1b §10, guest completion callback as cleanup mechanism | Reject | [Synchronization and terminal cleanup](../../guest-io-architecture.md#synchronization-and-terminal-cleanup): mandatory native safety cleanup is callback-free and cannot depend on delivery through closed EXEC admission. |
| IO.1b §8, Linux multishot and Windows x86-32 stress cases | Adopt | [Extensibility and performance](../../guest-io-architecture.md#extensibility-and-performance): stable ownership mechanisms may be reusable; guest layouts, handle allocation, signals and completion semantics remain specialized. No target expansion. |

## Evidence interpretation and accepted-correction preservation

The inspected source still uses three owning `StandardHandles` slots and the
bit-63 token encoding; `WriteFile` stages 16 KiB chunks, supports only the current
standard-output subset and rejects nonzero OVERLAPPED. `GuestBuffer` remains a
scoped invocation borrow. These files and the Darwin descriptor/CRT output
implementations are unchanged from IO.1b's audited baseline. The relevant
`managed_process.cpp` change since IO.1a checks `reservePrimaryStackSlot()` failure
before publishing core borrows; it does not alter terminal stream finishing,
descriptor reset or public result ordering.
[Standard handles](../../../runtime/src/compat/win32/standard_handles.cpp) ·
[WriteFile](../../../runtime/src/compat/win32/console.cpp) ·
[Scoped memory adapter](../../../runtime/include/forge/service_memory.h) ·
[Managed lifecycle](../../../runtime/src/managed_process.cpp)

The preceding statements are **current source inspection**, not new executed
production tests. The broader baseline and actual validation runs are recorded
by the reconciliation's applicability/validation companion. In particular,
changes to MEM internals require current applicability assessment; unchanged
service adapters do not establish the new first-consumer memory contract.

The [IO.1a.1 corrections](../guest-resource-qualification/README.md#independent-io1a1-lifecycle-model)
remain material inputs: the independent reservation model distinguishes pending
publication from storage retention; semantic predicates bind the complete
historical fixture inventories; Windows semantics do not become a mandatory
multi-guest resource model. Its eight lifecycle scenarios are serial model
results. Historical native aggregate assertions do not reveal native values or
concurrent schedules the original fixture did not record.

The [IO.1b.1 correction record](../guest-io-qualification/validation.md#review-finding-disposition)
retains all four corrections: explicit A/B original-binding authority for
synchronous operands; substantive validation of the failed Windows closure
receipt; actual per-schedule traces for the v2 lifecycle model; and pinned
historical producer/build/execution/instrumentation contracts. Historical v1
models remain summary-only. The 20 v2 schedules select `T < P < D` for that model;
they neither qualify every notification carrier nor prove native synchronization,
deadlock freedom, fairness or bounded drain. Receipt consistency is not
independent authentication of execution.

No item in this inventory converts historical native evidence, sanitizer scope
or logical-model success into production file/socket support. No historical
receipt, producer, expectation, model trace or failed outcome is rewritten.
