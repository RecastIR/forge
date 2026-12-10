# Guest I/O architecture

## Status and scope

**IO.2a contract with bounded INT.2 acceptance.** The first-file portions of
MD01–MD07 and MD11–MD13, and only their corresponding IO-A contracts, are
accepted under **INT2-D08**, approved on **2026-12-09 (EST)** in the
[maintainer decision](https://github.com/RecastIR/forge/pull/97#issuecomment-7572871576).
The [accepted first-file scope](#int2-accepted-first-file-scope) is normative
design for FS-P1 read-only synchronous files. MD08–MD10 and all unrelated IO.2a
scope remain pending. The original IO.1a/1a.1, IO.1b/1b.1, FS.1/1a and NET.1/1a
investigations retain their history; merging them did not adopt their proposals.
Acceptance implements no additional API or target. Windows x64 → macOS ARM64
remains the sole implementation target.

Reconciliation baseline: **`d506ded76d20c8575bbf78373a9eb147659e0770`**, fetched
from `main` on December 8, 2026. All four corrected research packages are present
unchanged at that baseline. Exact heads, squash/merge identities, historical
producer preservation, source applicability and validation are in the
[baseline record](research/guest-io-reconciliation/baseline-and-validation.md).
Statements about current production mean that revision, not a research
document's older use of the word “current.”

The accepted first-file direction is **Windows-owned typed resource state,
concrete native owners, scoped synchronous operations, and a small
acquisition/publication protocol**. Start with an owned ordinary file, then a translated synchronous
file consumer. Winsock occurrence state, a nonblocking TCP consumer, server
acceptance and UDP remain separate proposed milestones. Neither the bounded
file direction nor the proposed TCP direction depends on a general asynchronous
engine.

This specification owns I/O composition only. The [runtime](runtime-architecture.md),
[MEM](guest-memory-architecture.md), [EXEC](research/guest-execution-state-research.md),
[CONC](research/concurrent-guest-execution-research.md),
[RTP](runtime-provider-architecture.md),
[ARCH](research/guest-architecture-extensibility.md),
[HOST](research/host-platform-portability.md) and
[CPU qualification](instruction-qualification.md) contracts retain their domains.
Any necessary change to one of them requires that track's review.

### Reading and evidence rules

| Record | Purpose and authority |
| --- | --- |
| This document | Accepted first-file decisions/invariants and their still-open implementation gates, plus explicitly pending wider IO.2a recommendations; exact partial acceptance is recorded below |
| [Resource/operation dispositions](research/guest-io-reconciliation/resource-operation-dispositions.md) | Every original IO decision, invariant, risk and verification gate mapped to a disposition |
| [Filesystem/network dispositions](research/guest-io-reconciliation/filesystem-network-dispositions.md) | FS proposals/invariants/gates and NET decisions/invariants/gates mapped without rewriting their histories |
| [Consumer walkthroughs](research/guest-io-reconciliation/consumer-walkthroughs.md) | Design validation of IO-C01–IO-C13; **not** execution evidence |
| [Readiness and handoffs](research/guest-io-reconciliation/readiness-and-handoffs.md) | Implementation prerequisites, cross-track ownership, dependency graph and maintainer choices; not the IO.2b task backlog |
| Original four research packages | Immutable historical investigations and their native observations, bounded models, limitations and review corrections |
| Production source and applicable tests | Implemented behavior; a proposed interface or passed logical model is not production support |

There are five distinct claim classes: verified current source behavior;
qualified native reference behavior; bounded logical-model results;
architecture with its explicit accepted or recommended status; and unverified
future implementation. Historical
qualification supports a recommendation only within its recorded scope. A
walkthrough, merge, checksum or documentation check closes no production gate.

## Decision ledger

The [first-file acceptance table](#int2-accepted-first-file-scope) identifies the
accepted portions of the entries below by existing maintainer choice and IO-A
identifier. Those portions are normative design requirements; other uses and
extensions remain **recommended, pending acceptance**. In particular, D08
accepts neither IO-A10's retained-operation extension nor IO-A16–IO-A18's network
contracts. Source-item dispositions retain the original Adopt, Refine,
Consolidate, Defer, Reject, External dependency and Requires maintainer decision
classifications. Historical “Adopt” classifications alone are not approval; the
explicit bounded INT2-D08 record supplies acceptance for first-file scope.

| ID | Selected decision | Contract |
| --- | --- | --- |
| IO-A01 | Keep process lifetime, memory, execution and provider authorities where they are; composition owns Windows I/O state | [Ownership](#ownership) |
| IO-A02 | Separate ordinary HANDLE, SOCKET, CRT descriptor and FILE namespaces; share only demonstrably reusable slot/settlement mechanisms | [Representations](#representations) |
| IO-A03 | Use compact indexed, typed bindings with independent internal incarnations; preserve legacy standard tokens | [Representations](#representations) |
| IO-A04 | Resource storage has one owning typed pool; semantic references, acquisition reservations and operation grants are separate counts/obligations | [Ownership](#ownership) |
| IO-A05 | A move-only scoped acquisition reservation orders publication with cutoff and last-reference cleanup | [Acquisition](#acquisition-and-retirement) |
| IO-A06 | Lookup establishes identity and the particular operation/publication authority before lookup exclusion ends | [Admission](#acquisition-and-retirement) |
| IO-A07 | Close consumption, semantic cleanup and final native release are family-specific | [Closure](#closure-contracts) |
| IO-A08 | First operations stay synchronous on the admitted native chain, with scoped state and bounded staging | [Synchronous operations](#synchronous-operations) |
| IO-A09 | Select verified whole-call stability (A) for first consumers; require MEM original-binding access (B) for profiles that cannot prove A | [Memory authority](#memory-authority) |
| IO-A10 | Retained operations are an extension at the first escaping obligation; preserve all six independent operation dimensions | [Retained operations](#retained-operations) |
| IO-A11 | Explicit occurrence path context and cooperative filesystem domain; local case-insensitive APFS, bounded ASCII paths first | [Filesystem](#filesystem) |
| IO-A12 | Pinned object identity, independent open instances and bidirectional sharing from the first ordinary open | [Filesystem identity](#filesystem-identity-and-sharing) |
| IO-A13 | OPEN_EXISTING first, CREATE_NEW next; publication failure preserves creation; defer existing-object destructive dispositions | [File acquisition](#filesystem-acquisition) |
| IO-A14 | Owned ordinary opens use an explicit 64-bit cursor and positioned I/O; captured streams preserve shared native position | [File position](#file-position-and-provider-state) |
| IO-A15 | Preserve existing standard-stream capture; initially exclude arbitrary file/socket imports and incompatible regular-file overlap | [Providers/imports](#providers-and-imports) |
| IO-A16 | Winsock startup is occurrence state, provider identity is RTP-owned, WSA and Win32 use the existing thread error cell for the selected profile | [Winsock state](#winsock-occurrence-and-error-state) |
| IO-A17 | TCP client first, server second, unconnected controlled-peer UDP third with its ICMP gate | [Networking](#networking) |
| IO-A18 | One socket owns its connection-attempt state and consumed-error latch; readiness never reserves a transfer | [Connection/readiness](#connection-state-and-readiness) |
| IO-A19 | Guest compatibility admission and embedding permission are distinct; neither host namespace is a sandbox | [Host policy](#host-policy) |
| IO-A20 | Capture native outcomes immediately; translate by API/family/mode/state; retain committed effects across late faults | [Errors/effects](#errors-and-effects) |
| IO-A21 | Use short admission/registry exclusion plus logical reservations and local resource serialization; no broad lock across native waits | [Synchronization](#synchronization-and-terminal-cleanup) |
| IO-A22 | Finish all Forge-owned native obligations before public EXITED/FAULTED return; no guest execution after internal terminal publication | [Terminal cleanup](#terminal-sequence) |
| IO-A23 | Introduce only common mechanisms needed by concrete consumers; reject universal resource/service/async frameworks | [Infrastructure](#infrastructure) |
| IO-A24 | Keep guest ABI policy, family semantics and native mechanisms distinct; measure costs with consumers | [Extensibility/performance](#extensibility-and-performance) |

## Ownership

The names below describe responsibilities and possible internal value types,
not new public ABI objects or a requirement for one class per row. Keep source
placement consistent with the [component guide](design-guide.md#adding-a-runtime-service).

| Component | Authoritative state and owned obligations | Borrows/retains and dependencies | Admission and retirement; responsibilities elsewhere |
| --- | --- | --- | --- |
| Managed process composition | One occurrence's core image/execution and Windows state; selected policy/domain references; startup/rollback order | Existing `LoadedProcess`, `ProcessImage`, `WindowsProcessState`; stable artifact inputs | Existing Ready/Running/result gates; retire I/O before public terminal publication. Does not implement another EXEC or MEM authority |
| Windows binding namespaces | HANDLE/SOCKET entries, their slot incarnations, grants/attributes, pending slot capacity, live binding membership | Typed resource IDs; process admission; legacy standard-token route | Publish/remove under occurrence admission ordering. Does not own path semantics, CRT descriptors or native kernel state |
| Typed resource storage | Stable file-open/socket storage and counts of live bindings, pending publication, native users and cleanup dependencies | Occurrence-owned, lazy bounded typed pools; explicit domain references for files | Destroy only after all counts/obligations settle. Storage survival confers no operational authority; no universal base class |
| File-open semantics | Access/share categories, cursor, open mode, semantic cleanup phase; one concrete native owner | Pinned filesystem object claim, domain, scoped operations; same-open duplicate memberships | Admit permitted file operations while usable. Retire share/identity obligations only after native-effect-capable users finish. No socket or MEM policy |
| Socket semantics | Transport/direction state, guest mode, connection attempt and error observation, socket cleanup phase | Concrete native socket owner, Winsock epoch/provider selection, endpoint policy | Socket-specific operation/close gates; no file cursor or filesystem share mask |
| Native capability owner | Exact descriptor/handle close or transfer responsibility and native borrower lifetime | Narrow Darwin operations; later HOST-specific concrete owner | Once-only native release after last use. Does not choose HANDLE values, guest errors or Windows shutdown semantics |
| Pending acquisition | One reserved target slot/quota plus authority to publish a selected resource incarnation; private native owner until transfer | Scoped process admission; source grant if duplicating; family and domain reservations | Commit or abort exactly once, including abandonment. A target cutoff can reject commit. Not an always-allocated operation registry |
| Admitted operation | One scoped resource grant, admitted operand policy, native result/progress and unsettled publication | Original resource/native owner; current EXEC invocation; MEM checked access and bounded staging | End after native and output obligations settle. A retained form is introduced only for work escaping this scope |
| Filesystem domain | Root/mount capability policy; object-incarnation registry, pending/live sharing and import exclusions, parent-name intents, unidentified-creation reservations | Shared explicitly by participating occurrences in one embedding composition | Bounded metadata admission and logical intents; release records before their final identity pin. No ownership of process execution or FILE buffers |
| Occurrence filesystem context | Drive mappings/context snapshot and path-profile selection | Retains configured root capabilities/domain; request snapshots own decoded paths | No native `chdir`; cutoff forbids new resolutions, admitted requests settle. No permanent path-as-object identity |
| Winsock occurrence | Startup balance, provider binding/epoch and owned socket membership | RTP-selected provider identity, core thread record for error storage | Final cleanup retires that Winsock epoch's sockets; reinitialization creates fresh admission. Process retirement is permanent |
| Notification carrier (future) | Carrier-specific registrations, queued delivery identity and suppression/delivery obligations | Retained operation identity and explicit EXEC admission | Introduce with a named event/message/IOCP/APC consumer. No general queue for synchronous calls |
| MEM | Allocation/view/backing identity, permission, stack safety, mutation ordering and actual guest accesses | Existing core address space and checked copies | I/O cannot mint a memory grant, keep its own guest map or make a retained pointer authoritative |
| EXEC | Invocation identity, synchronous execution, pending-result checks, terminal cutoff and public lifecycle | Existing native call chain and process owner | I/O supplies settlement obligations; it cannot resume a sealed invocation or invent detached terminal work |
| CONC | Synchronization/progress contract and future shared-memory execution rules | Existing source locks and consumer-specific ordering | I/O implements reviewed local ordering; single guest execution does not suppress host/domain/kernel concurrency |
| Runtime provider | CRT fd table, FILE layout/buffers, errno, provider startup/cleanup and transfer policy | Explicit ownership/borrow of admitted platform resource; MEM for guest storage | Provider guest cleanup before EXEC seal; native finish while retained endpoint is valid. Never a second native-close/cursor owner |
| Embedder | Filesystem/network permission, shared-domain topology, external-alias and signal assurances, quotas | Stable admitted policy snapshot; diagnostics | Policy evaluated before each effect it governs; no policy callback with internal locks held. Isolation is a separate requirement |

### Component dependencies

```mermaid
flowchart TD
  E["Embedding composition"] --> P["Process occurrence"]
  E --> F["Shared filesystem domain"]
  P --> W["Windows compatibility state"]
  P --> C["MEM and EXEC core"]
  W --> B["Typed bindings and grants"]
  W --> R["Runtime provider state"]
  B --> O["File opens and sockets"]
  R -->|"explicit platform dependency"| O
  O -->|"file claim"| F
  O --> H["Concrete native owners"]
  W -->|"checked access and admission"| C
```

### Ownership and settlement

```mermaid
flowchart TD
  P["Occurrence owns typed storage"] --> R["Resource incarnation"]
  A["Scoped acquisition"] -->|"pending publication obligation"| R
  B["Published binding"] -->|"live semantic reference"| R
  O["Scoped operation"] -->|"specific grant and native borrower"| R
  R --> N["Native owner"]
  R --> S["Family semantic state"]
  S -->|"no live or pending authority"| C["Begin family cleanup"]
  O -->|"settles native use"| D["Drain obligations"]
  C --> D
  D --> X["Release native owner and storage"]
```

The occurrence is the storage owner, not a process-global service locator.
Initial resource references can be checked stable indices into typed pools,
with scoped borrows and explicit counters, rather than shared pointers on every
call. A pool must not move/destroy a borrowed resource. A future operation that
outlives an occurrence needs an independently reviewed owner; it is excluded
from the first profiles and from current public terminal guarantees.

Avoid cycles: providers retain platform dependencies, but file/socket owners do
not own providers; opens retain the filesystem domain, but domain records store
claim identities/non-owning membership rather than owning the opens; operation
owners may retain resources, but resources do not own an operation which owns
them indefinitely. Future carrier backreferences are identities or removable
registrations, with an explicit teardown owner. Native owners never own guest
processes or callback closures implicitly.

## Representations

**Recommended internal encoding for first new bindings:** use separate bounded
ordinary-HANDLE and SOCKET indexed tables, with a statically specialized slot
mechanism in Windows compatibility. Reserve 12 slot bits, 17 nonzero visible
generation bits and two low tag bits in a positive 31-bit issued value:

`value = (generation << 14) | (slot << 2) | family_tag`.

The proposed HANDLE tag is 0 and SOCKET tag is 2. Generations are 1–131071;
slots are 0–4095, with the socket profile initially limited to 1024 live slots.
Zero-extension produces the Windows x64 ABI value. This is Forge's opaque
encoding, **not** a claim about Windows' allocator or a public stable bit layout.
The compact split gives constant-time indexed lookup and bounded exhaustion;
IO-G02 must qualify it before production. Allocation remains lazy; unused
profiles need not allocate these tables.

Decode new ordinary/socket tokens only in this zero-extended positive-31-bit
form. Other high bits are rejected rather than normalized, except the exact
existing standard-token route and separately admitted API pseudo-values. SOCKET
zero is unissued by this codec; it is not claimed to be Winsock's invalid-socket
sentinel. Visible-generation retirement can exhaust issuance even with spare
active quota; report resource exhaustion without wrap or alternate unchecked
encoding. Limits charge reserved as well as live slots.

Internally carry occurrence identity, namespace, slot incarnation and typed
resource incarnation separately from guest bits. Use wide, checked internal
incarnations. Reuse a slot only after its binding is removed; retained grants
refer to the original resource, never look the number up again. Exhaust a slot
before its visible generation could wrap; exhaust internal IDs rather than
reuse them while observable. No stale guest-value rejection guarantee is
asserted beyond the chosen finite issuance contract. Future wider admission or
alternate representation needs an explicit compatibility review.

| Representation | Recommended owner/meaning | Reserved values, lookup and interoperation |
| --- | --- | --- |
| Ordinary HANDLE | Windows occurrence table; entry holds type, resource incarnation, granted rights and handle attributes | NULL/all-ones invalid according to the API; resolve pseudo-handles before ordinary lookup. Decode only the admitted value forms; never blindly mask high bits or cast to a native pointer/fd |
| SOCKET | Separate Windows socket namespace with socket rights/mode/epoch rules | `INVALID_SOCKET` is pointer-width all-ones. Chosen tokens never equal it. `closesocket` dispatches here; ordinary `CloseHandle`/`DuplicateHandle` does not silently acquire socket semantics |
| Existing standard streams | Existing three slots and bit-63-tagged tokens, owned by `StandardHandles` | Preserve exact existing issuance, missing-slot NULL, selector and error behavior. Explicit legacy lookup route precedes new-table decode; no arithmetic reinterpretation of old tokens |
| Future standard selection | An occurrence-owned selector can refer to a platform binding after migration is qualified | Selection itself is not another owning native descriptor or independent close authority; no SetStdHandle or close/duplicate expansion in the legacy milestone |
| CRT fd | Signed provider-scoped index with that CRT's reserved/invalid values | A CRT table may own a guest platform binding or borrow an explicitly declared one; descriptor 0/1/2 never means native fd 0/1/2 automatically |
| CRT FILE-like object | Provider-owned guest-memory representation, buffering and associated fd identity | Guest address is validated by MEM and provider identity, never cast to native FILE*. Keep the current legacy MSVCRT records/descriptor −2 behavior unchanged |
| Special/pseudo handles | API-defined interpretation in Windows compatibility, often context-relative | Not permanent entries. A process/thread pseudo-handle does not gain arbitrary close/dup authority; unsupported families are rejected deliberately |
| Future guest descriptor namespace | Its own platform representation and reserved values | May reuse bounded slot/storage/settlement mechanics after a concrete consumer, never Windows access masks, pseudo-values or closesocket policy by default |

Type discrimination uses a small explicit tag plus typed resource index and a
switch at the family boundary. Do not require virtual dispatch. Store admitted
Windows access/attribute bits where Windows uses them; resource state holds
open-wide sharing categories. Validate requested access separately from granted
access, host permission and native capability. No universal rights enum is
needed for sockets, CRT providers or another guest OS.

Numeric separation is an implementation convenience, not proof that real
Windows namespaces are universally disjoint. Any API that interoperates with
multiple families needs an explicit family route and its own qualification.
Cross-process duplication, inheritance, handle-width conversion and socket
handle-attribute interoperability remain gated; preserving a low-32-bit
representation does not implement those behaviors or Windows x86 support.

For enabled ordinary file APIs, an unissued/retired/wrong-type binding produces
the qualified ERROR_INVALID_HANDLE result; for socket APIs in an initialized
epoch it produces WSAENOTSOCK. Startup rejection remains WSANOTINITIALISED in
its API-defined order. CreateFileW failure uses INVALID_HANDLE_VALUE; socket
creation failure uses INVALID_SOCKET; missing standard streams still return
NULL. These are API rules, not one generic invalid-value constructor, and do
not reorder earlier argument/MEM/profile checks.

## Acquisition and retirement

IO-I14 and IO-I15 are preserved as requirements, not merely storage rules:

* **IO-I14:** while lookup is excluded from removal/rebinding, establish the
  original identity **and** the specific operation or acquisition grant. Only
  then release exclusion. A retained raw resource pointer is insufficient.
* **IO-I15:** publication has valid acquisition authority for the original
  resource and target at commit. If retirement wins, ordinary publication
  fails. An earlier reservation may keep required family semantics alive until
  commit/abort; a storage pin cannot reopen retired admission.

Choose a **move-only, ordinarily stack-scoped reservation**. It carries target
occurrence/slot, resource identity or private construction owner, the exact
grant to publish, and any file/name/share or socket acceptance obligations.
Preallocate fallible bookkeeping before native effects where the API allows.
No heap allocation or acquisition registry is mandatory for a synchronous call.
A cross-call reservation would need a new concrete retained owner and budget.

Preparation reserves both binding capacity and stable resource-storage
capacity. A private acquisition owner holds new resource/native state until a
single transfer into the occurrence's typed storage, before a published entry
can refer to it. From that point, the pool is the storage owner and the
reservation owns only pending authority/claims. Abort retires staged storage
after its obligations settle. There is never simultaneous private and pool
ownership or a fallible late allocation required merely to make an owner.

| Phase | Owner and admission | Settlement/failure |
| --- | --- | --- |
| 1. Private preparation | Request owns decoded inputs and prepared capacity; process/profile/policy validated | Release private preparation on failure; no invented guest binding |
| 2. Acquisition admission | Reservation owns target capacity and pending publication authority; duplication also admits the source | Source last-close cannot erase state an admitted reservation is entitled to use; target cutoff still rejects publication |
| 3. Native acquisition | Immediately wrap every acquired native capability in its one concrete owner | Native success can commit creation/connection effects before publication; failure preserves actual outcome |
| 4. Pending reference | Reservation owns unpublished resource and family/domain claims | Storage alone has no publish right; namespace exhaustion is normally eliminated by earlier reservation |
| 5. Publish or abort | Under target admission order, install live binding ownership **before** consuming pending authority | Commit once; otherwise consume reservation once and dispose unpublished owners, preserving effects |
| 6. Operation admission | Resolve binding/type/grant and acquire scoped native-use authority under exclusion | No late relookup by guest handle, native fd or resource address |
| 7. Binding retirement | Family close rule chooses consuming removal or leaves binding live on nonconsuming failure | Other bindings/pending grants remain independent; stale grants cannot start new work |
| 8. Semantic cleanup | Family closes new admission and performs its last-reference obligations when live/pending authority is gone | File share release must wait for users that can still commit file effects; socket shutdown is not universal cleanup |
| 9. Native borrower drain | Admitted operations, native provider finishing and future registrations settle | Retention is still charged; cancel request is not drain acknowledgement |
| 10. Native ownership settlement | Remove the final filesystem identity association under domain ordering before its last pin can close; one owner closes/transfers under the concrete platform release contract | Preserve native failure and consumption status; never close a reused integer again |
| 11. Storage destruction | Typed pool removes dead resource after all dependencies are gone | Native/identity obligations already settled; remaining domain/process bookkeeping releases |

These are obligations, not a forced total order between unrelated dimensions.
Semantic cleanup can start while storage or a native borrower remains. A family
must delay an action whose prerequisites have not settled. For the first
synchronous consumers, no native request escapes the initiating call, so the
drain is normally a scope exit rather than a background activity.

### Publication versus cutoff

Occurrence admission has one monotonic terminal cutoff. Publishing a reserved
binding and closing target admission are ordered by the same occurrence gate.
If commit wins, retirement sees and retires that binding. If cutoff wins, the
reservation aborts, retaining enough state to settle native work. It is never
converted into an invisible live guest reference merely to arrange cleanup.

Same-open duplication uses a pending family reference as well as a target slot.
The source can close after that reservation without triggering premature
last-reference cleanup. Abort after source close performs the now-due cleanup;
commit transfers pending to live authority without a gap. A storage-only
reference cannot duplicate after cleanup. Target exhaustion, failed preparation,
abandonment and moved reservations must all be covered by IO-G03.

Creation, accept, duplication, future import and ownership transfer share this
settlement shape, not a universal native transaction. An unpublished accepted
socket is closed; its peer connection was still accepted. A CREATE_NEW file
remains created after a late publication failure; no automatic unlink attempts
to erase it. Truncation, when later qualified, also cannot be rolled back by
closing the descriptor.

### Closure contracts

| Family/action | Consumption and semantic effect | Native settlement |
| --- | --- | --- |
| Ordinary CloseHandle | Reject invalid/wrong-family/protected bindings without consuming; otherwise retire one binding | Same-open duplicates and pending acquisitions preserve the open; final native use controls release |
| Same-open duplicate close | Removes one membership, not one independent sharing/open/cursor identity | Do not create an unnecessary native dup for same-process HANDLE duplication |
| Socket shutdown | Changes qualified direction/transport state while binding remains | No descriptor release and no blanket cancellation/close rule |
| Socket close | Apply socket-specific consuming/nonconsuming rules before treating binding as gone | Initial profile excludes positive linger; its later WSAEWOULDBLOCK nonconsuming path must leave the socket usable |
| Native descriptor disposal | HOST decides whether a native release consumed ownership | No unconditional EINTR retry and no guest-close policy inferred from RAII destruction |
| Borrowed import | No native-close obligation transferred | Guest effects/close require an explicit origin contract; arbitrary borrowing initially excluded |
| Duplicated/transferred import | New duplicate or accepted transfer has one close owner | Duplication can share offset/status/transport; it is not isolation and cannot substitute for cancellation |
| Last-reference semantic cleanup | File/share, socket, provider and notification semantics choose their boundary | Physical storage may remain; retained storage grants no resurrection |

## Synchronous operations

The minimal path is a scoped call with an operation result/effect value, not a
registered asynchronous request:

| Stage | Required action | Failure and ownership |
| --- | --- | --- |
| Decode | Decode Windows x64 registers/stack, signed lengths and guest layouts through the existing service catalogue | Reject malformed/out-of-profile requests in their defined channel before new native effects |
| Admit | Check EXEC pending invocation, API profile and host permission; resolve original resource and operation grant once | Invalid binding/grant has no native operation; release any prepared acquisition |
| Authorize memory | Select verified A or supplied B for **each** operand, check extents/overlap, snapshot inputs and prepare staging | MEM faults/exhaustion propagate through the existing tagged path; no raw guest pointer escapes |
| Execute | Call concrete native mechanism with owned native storage and a valid native borrower | Keep broad locks released; capture return/count/error immediately |
| Settle effects | Record actual creation/position/data/option/error-consumption effects, including partial progress | Never replay a committed prefix or discard it because the API result cannot be delivered |
| Publish | Perform API-defined guest data, scalar, error and result writes under MEM/EXEC authority | Each output has independent authority; a late fault may follow earlier visible effects/outputs |
| Retire | Release scoped grants, scratch/native borrowers and uncommitted acquisitions | No per-call Forge native request/buffer/callback obligation survives call return; resource-owned connection state/kernel progress may remain. All Forge-owned obligations settle before public terminal return |

This is a responsibility order, **not a replacement for API-specific probe and
error order**. Existing WriteFile validates buffers and zeroes its DWORD count
before handle lookup, and rejects nonzero OVERLAPPED before buffer accesses.
Preserve that route and its 16 KiB chunk policy exactly. A new ordinary-file
route must share the qualified applicable observable order, not silently reorder
the legacy implementation to match a generic pipeline.

For new ordinary file calls, select at most 64 KiB per transfer request initially;
own one bounded staging span, snapshot the admitted write source before the
first native write, and do not read later guest chunks. Native short-progress
loops use the remaining staged suffix only, with overflow-checked cursor/count
updates, stopping at EOF/error as appropriate. Broader/chunked guest requests
need a separately qualified access/fault policy. This bound is a selected
milestone limit, not a Windows maximum. Stack/local scratch or occurrence-owned
nonreentrant scratch can avoid a mandatory allocation per call; no generic
buffer pool is required.

### Blocking admission

| Work | Initial execution choice | Actual prerequisites |
| --- | --- | --- |
| Metadata, path traversal, open/close | Synchronous current carrier | Even these calls can stall in the host; no latency guarantee. Explicit local-filesystem/profile admission and callback-free lifetime |
| Regular-file read/write | Potentially blocking synchronous call on current managed carrier | IO-G04 A, process close remains Busy while Running, owned staging, per-open cursor serialization, no broad locks; no promise of cancellable native filesystem latency |
| Explicit Sleep/positive waits | Preserve existing Sleep contract only; new I/O waits gated | New waits need EXEC wait/cutoff/drain and MEM scope rules, not a new state enum by assumption |
| Nonblocking sockets/zero-time readiness | Synchronous native calls with owned buffers | Concrete descriptors nonblocking, guest FIONBIO explicitly enabled before transport operations, bounded readiness conversion; kernel connection progress owns no Forge callback |
| Work escaping invocation | Deferred retained-operation consumer | Independent native owner/context, memory B or qualified equivalent, cancellation/terminal arbitration and bounded drain/carrier contract |

Regular files are **not** universally nonblocking. The initial profile accepts
that the host caller can remain blocked and cannot asynchronously destroy the
running occurrence. That is compatible with current terminal cleanup guarantees,
which promise settlement before return, not a hard termination deadline.
Embedders needing interruptible service, cross-thread retirement or bounded
latency must wait for the named EXEC extension. Do not create a universal worker
pool to conceal this limitation.

## Retained operations

Keep IO.1b's independent dimensions: **native execution, cancellation, guest
publication, notification, native ownership and final retirement**. Native
terminal completion is claimed once. A cancellation request/acknowledgement
does not imply terminal completion, and native completion does not imply
successful guest publication or delivered notification.

The future extension stores original operation/resource/acquisition/carrier
identities, exact granted actions, owned native request/buffer state, effect
progress, independent output bindings, a once-only terminal claim and budgets.
The resource grants native use; MEM grants original-binding access; EXEC grants
guest execution; the chosen carrier owns delivery policy. No operation-local
guest memory map or second cancellation/completion authority is allowed.

Before submission reserve every potentially retained record/buffer/carrier slot.
After guest-binding removal, native settlement still uses the original resource.
An old OVERLAPPED address cannot redirect a completion to a new submission;
operation incarnation is distinct even if MEM allocation identity is unchanged.
Native context never points into an expired host or guest stack. Invalid guest
reuse must not produce a host use-after-free; complete misuse detection is not
promised. Suppress obsolete publication/delivery only according to the carrier's
rules, and release safety obligations without executing guest code.

Introduce no retained-operation record, worker, queue, reactor or completion
registry until a concrete consumer has an obligation escaping the synchronous
scope. Socket-owned connection progress alone does not create that obligation.

## Memory authority

Adopt [IO.1b §5.4](research/guest-io-execution-architecture.md#54-minimum-synchronous-deferred-memory-contract)
without weakening it:

* **A — verified whole-call stability:** exclude conflicting allocation, view,
  backing, permission and relevant content mutation for the complete interval
  from operand admission through snapshots, native execution and publication.
  Include stack lifetime/metadata, host mutation, callbacks and re-entry.
* **B — identity-bound checked access:** MEM admits the original allocation,
  view/backing, extent and access; validates current permission and execution
  safety at actual access; and orders validation plus access against mutations.

**Select A with staging for the first files and sockets.** Current MEM provides
checked copies, identities and transactional mutations, but its service buffer
wrapper contains a numeric VA and is not a retained original-binding capability.
Current Running lifetime and single guest thread are ingredients of A, not its
proof. IO-G04 requires a complete consumer-specific source/test audit: no
callbacks/re-entry, no admitted conflicting host mapping or content mutation,
stable lent bytes under the embedding contract, live stack/invocation, and all
checked copies through MEM. A profile failing this audit remains blocked until
MEM supplies B; I/O does not fabricate a ticket or use a post-hoc generation test.

| Operand | First-consumer policy and exact authority obligation |
| --- | --- |
| File read destination | Own bounded native staging, publish actual valid prefix under A to original destination; cursor/native effects are retained if copyback faults |
| File write source | Snapshot complete admitted request (≤64 KiB) through checked MEM before native progress; use staged suffixes on partial native writes; broader chunk timing deferred |
| Socket send source | Snapshot the bounded positive TCP request (≤64 KiB); one nonblocking send attempt returns actual prefix/would-block; do not fill the whole request by hidden waits |
| Socket receive destination | One nonblocking receive into owned staging, copy actual prefix only to original A-authorized destination; consumed bytes cannot be re-received after a fault |
| Guest path | Bounded checked little-endian UTF-16 decoding including terminator; request owns resulting components throughout traversal; no retained guest pointer |
| Socket address input/output | Snapshot input before native effects, decode IPv4 explicitly; output sockaddr and signed length pointer are independent bindings; first profile requires full capacity and disjoint outputs |
| Transfer count | Separate original DWORD output for ReadFile/WriteFile; Winsock int return count is not a DWORD memory cell. Preserve each API's initialization/final-count/error order |
| Socket option | Snapshot exact input representation; separately admit output payload and signed length; return only qualified extent, including one-byte Boolean query results; SO_ERROR observation is effectful |
| Readiness sets | Snapshot count and original SOCKET identities first; retain grants, then authorize each output set independently. Preserve input timeval; reject unsupported overlap before observation |
| Future operation metadata | MEM binding plus operation incarnation, carrier rules and live publication authority; cannot be justified by A after invocation/stack retirement |

Initially reject unsupported overlap between independently addressed outputs
and between an output and an input still to be consumed, before native effects.
Input-only aliasing is allowed only after a specified complete snapshot. This
restriction is explicit unsupported-profile admission, not a claim Windows
rejects such aliases. Existing standard-stream overlap behavior remains intact.
Readiness can include the same socket in different distinct sets with explicit
Windows cardinality/order rules only within the
[restricted first profile](#connection-state-and-readiness); broader multi-set
membership and within-set duplicate entries are initially unsupported. All
guest extent additions, count multiplications, signed-to-size
conversions, native offsets and allocation charges are checked.

Mapping stability does not prove content stability, and staging does not grant
copyback authority. Stable A operands can still fail checked publication:
MEM.2a.4 write-realization preparation can exhaust resources. Prepare output
capacity before native work where available, but do not promise infallible
copyback or an atomic transaction across separate outputs. Preserve completed
outputs/effects and propagate actual MEM faults, exhaustion or internal errors.
No stack range survives its invocation through resource retention.

## Filesystem

Select **explicit Windows namespace context plus a cooperative filesystem
domain**, backed by concrete Darwin directory/file capabilities. This is not a
virtual filesystem or broker. Domain sharing is explicit in embedding
composition; occurrences with no shared domain are not promised Windows sharing
against each other. Unrelated native processes and the embedder's retained
descriptor aliases are outside cooperative enforcement.

### Initial filesystem profiles

| Profile | Selected capability | Preconditions and excluded neighbors |
| --- | --- | --- |
| FS-P0 | Existing standard-stream services unchanged | No general table/path/import contract implied |
| FS-P1 | CreateFileW OPEN_EXISTING, synchronous ReadFile, CloseHandle; GENERIC_READ first | Explicit local case-insensitive APFS roots, ordinary regular files, full two-way sharing and qualified memory A (otherwise qualified MEM B or rejection); translated read result checked through existing output |
| FS-P2 | GENERIC_WRITE/read-write and bounded synchronous WriteFile, same-open duplication when its API order is qualified | Exact write/count/partial-failure and cursor contracts; same-open duplication shares one native owner/cursor/share claim |
| FS-P3 | CREATE_NEW exclusive creation | Parent-name intent, unidentified-creation/import exclusion, retained identity and publication-failure effects; no automatic delete on failed publication |
| Later | Other dispositions, seek/size/flush and richer filesystem operations | The named source gates and IO-G15 remain; no comprehensive filesystem milestone is bundled into FS-P1 |

Shared first-profile scalar policy: desired access is GENERIC_READ,
GENERIC_WRITE or both when that consumer is enabled; share bits are the selected
READ/WRITE/DELETE mask; security and template arguments are null; no inheritance;
flags/attributes are exactly FILE_ATTRIBUTE_NORMAL. Do not infer that zero,
metadata-only rights, append, delete access or other flags behave equivalently.
FS-P1 selects the read subset rather than pretending all three access modes are
already implemented. Sharing exists from its first open, not only in FS-P2.
CREATE_NEW in FS-P3 additionally requires GENERIC_WRITE or combined READ/WRITE;
read-only creation is outside this selected profile.

Own an occurrence namespace snapshot with explicit drive-to-root mappings.
Initially admit only mapped drive-absolute ordinary DOS paths, at most 259
non-NUL UTF-16 code units plus terminator, within checked component/depth/native
limits. Decode through MEM and preserve spelling. Permit the selected ordinary
separator/dot processing at the guest level, clamp parent traversal at the
mapped guest root, and then traverse retained directory capabilities. Reject
relative/current-drive/drive-relative paths, extended/device/UNC namespaces,
trailing-dot/space and reserved-device names, alternate streams, short aliases,
unsupported separator/final-component forms, nonregular targets and traversed
symlinks/reparse-like indirection. Use the existing FS path corpus as the
qualification input, not a new inconsistent list.

ASCII case-insensitive comparison with preserved names is an **initial
milestone**. Reject directories outside the admitted alphabet or with ambiguous
case matches, rather than selecting the first entry or lossy-normalizing names.
Local case-insensitive APFS is the first host capability profile; admitting
case-sensitive APFS requires the separately qualified comparison adapter.
Unicode/ANSI and relative-path semantics remain FS-G01 extensions. No permanent
architecture limitation requires ASCII, one current directory, or one host
normalization rule.

Root directory capabilities and mount occurrence live with the domain/configured
mapping owner; admitted path requests retain the required context. No native
`chdir` and no persistent path cache are needed. The initial population and
namespace mutation policy is cooperative. No-follow/capability traversal does
not prove confinement against hostile replacement, mount changes or hard links.

### Filesystem identity and sharing

Use an acquired native capability's type and `fstat` identity within a retained
mount/volume occurrence to find a domain-owned **object incarnation**. Device/
inode numbers are lookup aids while pinned, not durable IDs. Every successful
independent open creates a new **open instance**, with its own descriptor,
cursor, desired access and sharing claim. Same-open duplicates have independent
HANDLE bindings/grants but share that open. Hard links/drive aliases converge
on the pinned object; name replacement does not retarget an admitted open.

The domain owns object records, claims and logical name reservations, but does
not own FileOpen objects back through shared pointers. An open retains its
domain and claim. Every observable object/share/import claim is backed
transitively by a live native owner in an open, pending acquisition or captured
import. Under domain ordering, remove the final registry association before
the last identity-pinning capability may close. Records keep identities and
metadata, not a raw fd to use after its owner expires. This avoids an owning
cycle and a gratuitous native duplicate per object. A future mapping or other
obligation that outlives every open must acquire its own explicit identity pin
before the old one can retire; it is not silently covered by this rule.

Sharing admission is bidirectional. For each live or pending open on the same
object, the new requested access categories must fit the old share mask **and**
the old access categories must fit the new share mask. A reduced-right duplicate
does not weaken its open's original share claim. Native access mode is not a
Windows sharing grant. The registry checks pending reservations as well as live
opens, including same-object aliases across participating occurrences.

Retain a claim while an admitted user can still commit effects requiring it.
The FS model's close/completion schedules committed the write before the close;
they do not justify removing sharing while an uncommitted write remains.
First synchronous calls settle before guest close can run, and host close is
Busy while Running. Future retained I/O must separately qualify the semantic
claim release boundary. Storage-only retention after all effects settle need
not keep sharing alive forever.

### Filesystem acquisition

For OPEN_EXISTING, reserve target/resource capacity, snapshot path/context and
admit policy; honor existing parent-name intents; acquire **without O_TRUNC**;
wrap the descriptor immediately; verify type/identity; atomically admit pending
object sharing/import compatibility; and publish the preallocated binding under
the occurrence gate. Conflict closes the unpublished capability and preserves
the qualified error. Path-based `stat` is not authoritative identity and an
operation never reopens a path to finish work on an already admitted open.

CREATE_NEW adds a logical intent keyed by pinned parent identity plus comparison
key and an unidentified-creation reservation in the domain. These are bounded
records, not locks held across native work. All participating opens of that name
honor the intent. An exclusive native create can commit before the new identity
is known. Once known, atomically replace the unidentified reservation with the
object's pending share/import claim under the same domain ordering used by
import publication. Only then can blocked import admission proceed.

An opaque regular-file import cannot prove nonoverlap while a creation's object
is unidentified. It may capture privately, but cannot publish until the
reservation settles. Cutoff forbids the creator's guest publication without
dropping the exclusion while native creation can still finish. Choose bounded
retry from a fresh request outside locks, or quiescent attach; no new guest
wait/worker is required. Exhausting that retry budget is an explicit composition
admission failure, not a fabricated Windows share violation. IO-G08/FS-G15 must
exercise this schedule; existing models do not close it.

Keep OPEN_ALWAYS, CREATE_ALWAYS and TRUNCATE_EXISTING deferred. Their future
sequence must acquire nondestructively, establish identity and sharing, validate
the cooperative name relationship, then truncate the **retained descriptor**.
No destructive effect before sharing and no second pathname open with O_TRUNC.
Closing an unpublished created/truncated owner settles ownership, not the
external effect. Do not add a persistent transaction journal to synchronous
creation merely to record that distinction.

### File position and provider state

New owned regular opens use a checked signed-64-bit-compatible **explicit cursor**
and positioned native reads/writes. The open's local serialization covers the
selected position, native progress and cursor update; advance by actual native
progress before attempting guest copyback. A later copyback fault does not
rewind it. Independently opened handles have separate cursors; same-open
duplicates share one cursor and native owner. No O_APPEND or native alias is
admitted in this owned profile. Seek/size APIs join later with overflow, negative
position and error-order qualification.

Captured standard streams retain their native open-description offset and
shared status flags. Do not assign them an independent cursor or change flags
to imitate private owned files. This concrete origin-dependent split is
intentional: native aliases are an observable embedding contract, not redundant
state to normalize away. CRT fd and FILE buffering retain/own the selected
platform open by an explicit transfer contract; FILE buffering does not own a
second cursor or close the same descriptor independently.

Preserve all deferred FS-G01–FS-G15 gates in the
[source dispositions](research/guest-io-reconciliation/filesystem-network-dispositions.md):
Unicode/relative paths, metadata/append, deletion/rename, broader actors,
enumeration/notifications, locks, streams/short names, advanced allocation,
reparse/confinement, mapped files, remote filesystems, devices/asynchronous files,
native close/partial errors/durability, production lifecycle and imports.
Successful write/close does not promise durable storage. Mapped-file authority
belongs to MEM; networked filesystem semantics are not obtained just by adding
sockets.

## Networking

Windows compatibility owns sockets and transport-visible state; concrete Darwin
owners and calls supply mechanisms. No file-sharing claim/cursor is attached to
a socket. Keep socket/resource incarnation, guest binding, connection attempt,
directions, endpoints, admitted operation and native descriptor distinct.

### Winsock occurrence and error state

One Windows occurrence owns the Winsock startup balance and current epoch.
Successful 2.2 startup increments the bounded count; call-local WSADATA
negotiation/output does not become a host-global Boolean. Initial selection is
one built-in ordinary provider identified through RTP's binding policy, not a
new provider catalogue. Additional version negotiation is a named extension.
WSAStartup returns its own failure code; successful/error-cell rules need their
specific reference cases.

Nonfinal cleanup decrements the balance without retiring the live epoch's
sockets. Final cleanup closes that epoch's socket admission, retires its
bindings and settles native owners. With the first synchronous profile there
are no pending completion carriers. Reinitialization establishes a fresh epoch;
old socket values/resources cannot become usable again. Process retirement is
different: its admission never reopens. Startup count exhaustion is a bounded
Forge resource outcome, not invented Windows version behavior.
Winsock cleanup covers its own epoch's sockets, not captured socket-backed
standard streams or another occurrence's native owners.

Use the existing core guest Thread last-error cell for WSAGetLastError/
WSASetLastError in this selected Windows profile. The validated NET-W01
observations show WSA/Win32 setter aliasing with thread isolation. Error domains
remain separate policies even when the physical cell is shared. Keep provider
CRT errno and native errno separate; Winsock SO_ERROR belongs to the socket's
observation state, not that thread cell. Multiple occurrences must not tear down
each other's startup state or overwrite each other's thread error record.

### Initial networking profiles

| Profile | Selected operations and bounds | Required boundary |
| --- | --- | --- |
| NET-P1 | WSAStartup 2.2, balanced WSACleanup, WSA error APIs; `socket(AF_INET, SOCK_STREAM, 0 or IPPROTO_TCP)`, FIONBIO and closesocket | One built-in provider, no import/duplication, no positive linger; occurrence/epoch and acquired-native-owner qualification |
| NET-P2 | Nonblocking IPv4 TCP connect, positive-length send/recv with flags 0, shutdown(SD_SEND), local/peer endpoint queries, zero-time select | Guest explicitly enables FIONBIO before any transport operation that may wait; ≤64 KiB transfer staging/request; IO-G04/10/11 |
| NET-P3 | Bounded local bind/listen/accept server | Explicit bind/listen/inbound policy, native ephemeral ports allowed, independent accepted identity and inherited-mode/options qualification; IO-G12 |
| NET-P4 | Unconnected controlled-peer IPv4 UDP bind/sendto/recvfrom, flags 0 | Separate production milestone; whole datagrams, zero-length messages, truncation/source output and NET-V14 ICMP/asynchronous errors required; IO-G13 |
| Later | Selected WSASocketW creation, blocking waits, IPv6, resolution, imports/duplication, notifications and retained transfers | Each named source gate remains; none blocks ordinary nonblocking TCP |

The native backend can keep its owned descriptors nonblocking from acquisition.
The guest still starts with Windows' blocking default; backend flags never
silently change that reported state. Initial transport calls made before guest
FIONBIO are rejected as out-of-profile instead of emulating blocking. Accepted
sockets reconstruct the selected listener inheritance and remain independently
owned. No raw native `accept` result proves guest mode/option correctness.

Selected WSASocketW is a small later creation extension, not a prerequisite:
AF_INET, explicit TCP or separately enabled UDP, null protocol-info, group zero,
WSA_FLAG_OVERLAPPED for synchronous use only. That creation flag does not enable
overlapped APIs. The zero-protocol/flag cross-products are not implied.

Select 1024 socket bindings per occurrence initially, charged with reserved
slots; separately bound native owners/resources still retained after logical
removal. Readiness inputs contain at most 64 entries per set. Staging is at most
64 KiB per active call; future UDP payload admission is at most 65,507 bytes.
All counts, startup obligations, resource slots and reservation capacity have
checked finite limits set before use. Quota exhaustion never evicts live state,
wraps identity or fabricates a native socket error.

### Connection state and readiness

Store the current attempt incarnation and necessary compatibility observation
inside its socket. A nonblocking pending connect can return while the kernel
continues progress; no per-call native buffer, callback or operation registry
is needed. Retain only guest-observable connection/direction state that native
queries cannot safely reconstruct. An error latch is necessary when observing
native SO_ERROR consumes information that Windows must later expose.

Under socket-state serialization: inspect the original descriptor's readiness,
observe SO_ERROR only under a qualified consuming-observation policy, and record
the raw native outcome plus guest-context interpretation against that attempt.
Zero SO_ERROR without independent readiness/completion evidence remains pending.
Darwin writable-plus-ECONNREFUSED must become the selected Windows exception
membership, not success/write membership. Repeated readiness reads do not clear
the guest error merely because an internal native query did. Guest SO_ERROR
get-and-clear consumes the compatibility observation at its qualified boundary;
a later output fault cannot justify querying native state again as if no
consumption happened. IO-G11 must settle exact consumption/re-observation order.

The recommended first getter sequence is: validate/prepare its original output
payload and length, capture the current attempt-bound error into a scoped
result, consume that guest observation once, then publish payload followed by
returned length. A preflight failure consumes nothing; a later MEM publication
failure preserves the already-consumed outcome. This is a selected composition
rule awaiting the API-specific IO-G10/11 test, not a new native observation. A
different Windows fault/consumption order found by that focused qualification
must be reviewed explicitly rather than hidden in the native helper.

Windows x64 fd_set is a count plus 64-bit SOCKET entries, not a native bitmap.
Decode/copy only the admitted layout; preserve timeout input; ignore nfds under
the Windows contract; use a scoped native poll with zero timeout without
indexing a bitmap by guest SOCKET. Require a valid nonempty requested inventory
and zero timeval for the first profile. Null sets are permitted; output buffers
are distinct. Reject within-set duplicates and unsupported overlap before
native observation.

For the first consumer, a socket appears in **one requested set**, except that
a pending-connect socket may appear in write and exception sets with mutually
exclusive completion membership. Broader simultaneous multi-set readiness and
its total-cardinality/output-order rule need a small targeted reference and
translated fixture; the historical one-membership observations do not establish
them. Multiple independently admitted sockets/sets remain bounded. Each result
returns original resource identities to original output bindings, preserving
defined order/extent and not inventing padding semantics.

Read readiness can indicate data, EOF/reset, or an accept opportunity. It is
neither a transfer reservation nor terminal operation completion. Transfer
calls still observe the actual native result. A stale readiness record retains
its socket/registration identity for rejection; a native registration borrower
additionally keeps the descriptor/context alive until deregistration and active
handlers settle. Those are different lifetimes. Zero-time polling needs no
persistent registration; persistent subscriptions and queued delivery are gated
with their first carrier.

### Options, transfers and closure

The first option selection is SO_TYPE get, SO_ERROR get-and-clear, SO_RCVBUF/
SO_SNDBUF get/set, and TCP_NODELAY get/set. SO_KEEPALIVE initially admits only
the observed default getter; enabled set/get is a small separately qualified
extension. Named Windows NODELAY queries and the default KEEPALIVE query
returned **one byte from four offered**, while the input Boolean payload and
ordinary integer options have their distinct four-byte contracts. Darwin
NODELAY true can be raw four. Convert semantic Boolean, capacity, returned
extent and signed length independently. Do not infer an enabled KEEPALIVE query
width or a general “all Boolean options” rule from default-only evidence.
Buffer sizes are host-characterized/clamped outcomes, not hardcoded equality.

TCP send returns actual positive prefix or the qualified error; it promises no
peer application delivery. A positive-length recv returns a prefix, an error,
or zero for the qualified drained graceful EOF case. SD_SEND changes only the
write direction; receiving and the socket binding remain live. Zero-length TCP
requests, other shutdown directions, OOB/PEEK/WAITALL and abortive/positive-linger
semantics remain extensions. Final socket close is not implemented as an
unconditional shutdown: other aliases, when later admitted, can change its
correct transport effect.

UDP preserves one datagram per operation, including valid zero-length messages.
Use a native mechanism with reliable truncation information; equality between
copied count and capacity does not prove truncation. On the selected Windows
truncation path, publish the qualified prefix/source fields and WSAEMSGSIZE
according to their independent output rules; the discarded remainder stays
consumed. A datagram send does not become successful partial-message delivery.
Native errors caused by earlier ICMP responses need NET-V14 qualification even
for unconnected UDP; controlled-peer success alone does not qualify them.

Retain all NET-V gates and explicit extension families in the
[source dispositions](research/guest-io-reconciliation/filesystem-network-dispositions.md):
blocking/timeout, IPv6, resolver allocation/free, import/duplication, advanced
options/reuse/exclusivity, positive linger, event/message readiness, pending
sends/receives, IOCP/APC, raw/multicast/scatter-gather and registered I/O.

## Providers and imports

Deferred address resolution creates provider-owned guest result graphs with
their matching provider free operation, using MEM for allocation/access
registration. It never publishes native libc pointers or assumes their buffer
lifetime is a guest lifetime. Its blocking, error and retirement contracts are
qualified with that resolver consumer; it is not a prerequisite for numeric
IPv4 TCP.

Preserve the existing import-driven capture and signal contract. Standard-only
embedders need not opt into a filesystem domain or migrate token values to
benefit from IO.2a. An occurrence that opts into the new filesystem profile
must register its relevant captured regular-file identities in that domain
before ordinary opens can be admitted. Existing callers outside that explicit
domain are external actors, not retroactively promised sharing.

| Origin | Native owner/close | Shared state and guest effects | Initial admission/retirement |
| --- | --- | --- | --- |
| Existing captured standard descriptor | Occurrence owns close-on-exec duplicate; host owns original | Native open-description offset/status remain shared; preserve signal assurances and current Win32/CRT writes | Preserve existing Ready capture/retry and terminal release; opt-in filesystem domain additionally requires overlap qualification |
| Guest-created ordinary file | File-open owns newly acquired descriptor | Explicit guest cursor, selected access/sharing; external object content effects remain real | Admit only FS profiles; settle pending/live/operation/domain obligations before final release |
| Guest-created/accepted socket | Socket owns independently acquired descriptor | Connection/directions/options and kernel progress; no native dup shortcut | Admit only NET profile and endpoint permission; accepted private owner exists before guest publication |
| Arbitrary borrowed native file/socket | Embedder would retain close responsibility | External alias, mutation, close and lifetime cannot be inferred | Initially excluded; later origin contract must define allowed guest close/shutdown/content effects and stable borrower lifetime |
| Arbitrary duplicated native file/socket | New duplicate would own one close obligation | Shares native open/transport/status state; duplicate does not reconstruct Windows rights/share or isolate shutdown | Initially excluded except existing standard capture; native alias/semantic-state contract required |
| Transferred native ownership | Caller owns until explicitly defined acceptance; runtime then owns exactly once | Transfer failure and already-committed semantic effects must be stated | Initially excluded; a later adoption API must specify whether a rejected transfer leaves caller ownership and must test every failure boundary |
| Provider-created descriptor/FILE | Provider owns its fd/FILE/buffer and declared platform dependency | File buffering and text transformation stay provider-specific; platform open owns the selected position/close authority | Implement alongside a named CRT consumer; _open_osfhandle/_fdopen/dup failure transfers cannot be guessed |

Do not infer Windows access/share provenance from native access flags. For the
initial opt-in filesystem domain, exclude overlap between unqualified captured
regular-file imports and ordinary file-open objects **in both directions**.
An ordinary acquisition checks live/pending import identity; a newly attached
occurrence checks live/pending ordinary claims before capture publication and
honors unidentified creation. Track native identity under a live capability,
not a path or fd number. Reject incompatible composition as unsupported; do
not invent ERROR_SHARING_VIOLATION for an unknown share mask.

Choose quiescent attachment/configuration plus bounded retry for conflicting
domain reservations. Existing occurrences may run independently, so quiescence
of the attaching occurrence alone does not remove shared-domain ordering.
An imported original held by the embedder remains outside sharing enforcement.
No flags are silently changed on captured aliases. Native cleanup proceeds
without guest execution and retains all endpoints needed by provider finishing.

### Host policy

Policy is an explicit embedding/composition input, evaluated separately from
guest API validity, guest rights and native OS permission. Default new FS/NET
profiles require explicit opt-in; preserve already-authorized standard capture.
Use immutable, validated policy snapshots or concrete typed admission checks
for the initial consumer, not a generic service registry or arbitrary callbacks
under locks.

| Effect | Policy location and time |
| --- | --- |
| Drive/root mapping and write access | Composition admits mapping/root capability; each open/create checks requested effect against it before native acquisition/effect |
| Network family/profile | Occurrence startup/socket creation admits selected provider/family/type and quotas |
| Connect/sendto | Check converted destination and direction before native attempt/message submission; resolution is absent initially |
| Bind/listen | Check local address/interface/port/listening permission before bind/listen; no implied permission from connect |
| Accept/inbound | Listener admits policy; if actual peer must be inspected after native accept, accepted owner remains private until peer admission; rejection closes it without denying that acceptance occurred |
| Imports | Composition checks origin, ownership, alias assumptions and FS overlap before publication |
| Quotas | Reserve binding/resource/native/staging/domain capacity before effects where possible; charge pending and draining obligations until settlement |
| Diagnostics | Embedder selects permitted diagnostic detail; keep precise internal failure/effect category without exposing raw pointers or using diagnostics as another authority |

A mapped root is not a sandbox. The shared host network namespace is not an
isolated guest machine; loopback, port collisions, interface reachability and
unrelated native actors are real host behavior. No broker, virtual network
interface, security-isolation subsystem or universal virtual filesystem is
introduced without a named requirement.

## Errors and effects

Capture native return values, actual progress, errno and effect stage at the
concrete native boundary **before** logging or cleanup can overwrite them.
Translate in the Windows API/resource-family adapter using operation, mode,
transport/open state and the selected profile. Reuse small preservation value
types such as count/error only when their meanings match; no universal errno
map or success-default constructor substitutes for semantics.

| Domain | Recommended handling |
| --- | --- |
| Defined Win32/WSA API failure | Correct API return sentinel and qualified thread error update/preservation; startup's direct error return is separate |
| CRT errno | Provider owns its policy/storage; do not overwrite it merely because WSA and Win32 alias their cell |
| Native errno/failure | Keep raw result and operation context; translate only qualified cases; unknown/ownership failures are explicit host/runtime outcomes |
| ABI malformed input | Decode width/sign/layout safely; API-invalid values follow measured error order, out-of-profile valid features follow unsupported admission |
| MEM access failure | Existing tagged guest-fault/exhaustion/internal-error path; preserve original binding, first fault and actual effect prefix |
| Resource grant rejection | Distinguish invalid/wrong-family handle, missing Winsock startup, rights denial and semantic retirement |
| EXEC cutoff | No guest continuation or late output; finish owned native obligations without inventing a guest API success |
| Host policy rejection | Explicit host-configuration/composition diagnostic, before effects when possible; no claim that Windows itself denied the same call |
| Unsupported profile | Use the existing tagged unsupported-result mechanism with a named capability reason, rather than pretend Windows rejected a valid request. Future concrete status assignments are consumer work, not a new ABI in IO.2a |
| Forge quota exhaustion | Existing resource-exhaustion category with quota/effect context; qualify native EMFILE/ENOBUFS etc separately instead of assigning a fabricated OS limit |
| Internal defect | Existing internal-runtime failure channel; preserve invariant diagnostics and native ownership, never report EOF/zero progress as success |

Preserve the currently implemented standard-write error behavior, including its
existing ERROR_NOT_SUPPORTED path. New profile admission is deliberately
distinguished from that historical implemented API contract; do not rewrite the
legacy behavior for stylistic uniformity. Exact new API output/fault/last-error
order is IO-G10, not established by the architectural selection alone.

**External-effect rule:** once an effect commits, a later internal failure
cannot make it uncommitted or authorize replay.

| Effect | Scoped record and later failure rule |
| --- | --- |
| File creation/truncation | Acquired object and effect/disposition outcome; abort closes owner, never claims the name/content stayed unchanged |
| Partial file write | Actual committed prefix and qualified error; retry only remaining staged bytes when native contract permits, never the whole request |
| Position change | Open cursor/native-description progress survives count/data copyback faults |
| Accepted connection | Private accepted owner and peer outcome; failed publication closes it but does not retract the peer-visible connection |
| Sent TCP bytes | Actual accepted prefix remains; no implied peer processing and no resend after an output fault |
| Consumed stream/datagram data | Staged prefix/message/truncation state remains consumed even if guest data or address output faults |
| Socket option change | Changed native/compatibility state remains; a later output failure does not justify repeating a state-changing call |
| Native shutdown | Directional effect retained even if later bookkeeping/publication fails |
| SO_ERROR consumption | Preserve captured native error/attempt context; guest observation consumes at its qualified API point, not by repeating the native query |

Ordinary calls keep these facts in scoped values until settlement, then expose
the appropriate result or diagnostic. Acquisitions keep them in their scoped
reservation; a connection's consumed-error state belongs to the socket because
later calls need it. Only an actual retained operation needs an enduring effect
record. No transaction journal is required for every call.

## Synchronization and terminal cleanup

Select the smallest exclusion scopes that protect each owner. For a first
occurrence, its admission/binding gate covers cutoff, slot publication/removal
and common live/pending counters. Typed resource state has local serialization.
The filesystem domain has short registry metadata exclusion plus logical
object/name/import reservations. The file cursor can hold its **per-open**
serialization through blocking native I/O, since that operation invokes no
guest callbacks and does not wait for another guest to release it. Socket
state serializes consuming error observations and close/submission.

Do not prescribe a universal lock hierarchy before concrete locks exist.
Instead preserve these immediate orderings and forbid their inverse dependency:

| Relationship | Required order and scope |
| --- | --- |
| Lookup/removal | Validate entry and acquire original grant/native-use obligation before removing/rebinding can win; release namespace exclusion before native work |
| Admission/semantic retirement | Live/pending authority and family usable/retiring state ordered together; storage references alone cannot admit |
| Acquisition/publication/cutoff | Reserve first, prepare native/family state, commit under occurrence cutoff; failed commit settles reservation rather than recreating a binding |
| Domain/namespace publication | Hold a pending domain claim through namespace commit; pending and live claims both exclude conflicts. Commit live ownership before dropping pending authority, then settle domain bookkeeping without holding process/registry locks over native work |
| Sharing/destructive effects | Object share verdict and logical name intent precede destructive use of retained capability; no global domain lock across native open/truncate |
| Cursor | Serialize position selection, native progress and cursor update on the open; guest copyback cannot undo the update |
| Native submission/close | An admitted native borrower prevents native owner release; family close may end new admission earlier |
| Connect/readiness/error | Socket/attempt identity and one serialized native-error consumption; independent readiness results never retarget a replacement socket |
| Registration removal/fd reuse | Future deregistration and active-handler acknowledgements precede native owner release; stale queued identity and active native borrower are different obligations |
| Memory mutation/publication | First profile proves A; otherwise MEM B validates and accesses under the same mutation order, including stack safety |
| Notification/EXEC cutoff | Delivery needs current carrier plus EXEC grant; cutoff can suppress only according to carrier rules; native safety cleanup needs no guest execution |
| Provider/resource cleanup | Finish applicable provider writes while its platform dependency/native owner remains live; release those cleanup grants before final native close |

Use reservations to avoid nesting an occurrence gate around domain/native
work. Pending claims are conservative admission state while publication commits;
no participant treats their temporary pending/live label as permission to
ignore sharing. A resource cannot be destroyed between grant establishment and
its use. If an implementation needs two metadata locks, it must document the
bounded pair ordering and prove no path reverses it. Do not hold the instance,
process, namespace or domain registry lock through guest callbacks, native
blocking work or waits for a reservation holder.

Single managed guest execution still permits independent occurrences, host
actors, external aliases and native kernel progress. Shared-domain admission
needs synchronization immediately; general guest threads remain a separate
CONC/CPU/MEM milestone. Host C++ data races cannot implement guest memory order.

### Terminal sequence

There are two different publication events. The **internal tagged terminal
execution result** seals guest execution. Later, after native finishing, the
managed API publishes the **public EXITED/FAULTED state and result**. IO.2a
preserves both [RTP boundaries](runtime-provider-architecture.md#termination-responsibilities).

Before the internal seal, only existing API-authorized guest cleanup runs:
CRT exit handlers for exit/_cexit as applicable, not generic callbacks added to
ExitProcess, abort, fault or host destruction. A terminal callback stops its
dispatch loop. After the seal, no guest code or operation-result publication
into guest-supplied operands is resumed; the native call chain propagates the
result and EXEC retires invocation and stack before host resource retirement.
Existing native provider finishing can still update its own owned FILE
bookkeeping/storage under the current contract. Such owner-internal cleanup is
not guest execution, a new result delivery, or authority to write an expired
guest operand.

For the proposed resource extension, host retirement then satisfies this
ordered dependency sequence without changing the existing observable contract:

1. Close new resource/acquisition/publication admission at the occurrence cutoff.
2. Settle pending acquisitions: prevent publication, retain reservations/owners
   until any already-started native work finishes, commit no resurrection.
3. Retire live guest bindings, preserving admitted operation/provider cleanup
   dependencies on the underlying native owners.
4. Begin family semantic cleanup. Retain file sharing needed by remaining
   effect-capable native finishing; do not add universal socket shutdown.
5. Cancel where specified and drain already-submitted operation work. Initial
   calls have already settled per-call work; no detached background work is
   introduced. Do not wait here for reserved provider-finishing dependencies:
   they remain valid solely for step 7, or cleanup would wait on itself.
6. Settle notification obligations without guest execution. Initial profiles
   have no such carriers; later suppression/delivery policy must be qualified.
7. Finish provider-native obligations while their endpoint grants remain valid.
   Existing legacy streams flush only for returned/exit results; faults skip
   that finish. The native finish is not guest execution and settles its own
   native use and cleanup grants before final owner release.
8. Complete family claim retirement, remove last identity associations, and
   release all native owners/cleanup dependencies. Captured descriptors close
   on fault as well as exit; retain host-owned originals.
9. Publish the existing public terminal state/result, after the above obligations
   have settled. Later process close retires mappings before their backing owners.

Steps describe dependencies, not a command to reorder existing standard-stream
code: today's `finish` before `standardHandles.reset()` is preserved. The first
extension must qualify that the result handed to the caller still observes
complete native resource cleanup. Kernel transport evolution after a legitimate
final socket close is not a Forge-owned escaped callback or borrower.

A profile with an uncancellable retained operation, an outstanding callback,
an unqualified native-close ownership outcome or a cleanup wait that depends on
guest execution is **gated** until it can meet this boundary. Do not turn a
release failure into an ignored destructor error, retry a possibly reused fd,
or report completed cleanup with an unowned obligation. Resolving a different
public termination promise belongs to EXEC/RTP/embedding review and is rejected
as an implicit IO.2a change.

## Infrastructure

| Mechanism | Classification | Concrete consumer and architectural reason |
| --- | --- | --- |
| Core process/thread/invocation identity and admission | Already exists and can be reused | Existing output and all new calls; no new process authority |
| Guest binding table | New mechanism required before first ordinary consumer | CreateFileW/CloseHandle need bounded typed entries, slot reservation and incarnation; existing three standard slots are not a general table |
| Resource identity/storage | Introduce alongside concrete file/socket consumer | FileOpen and Socket have distinct state/lifetime; share checked identity/slot primitives only where useful; no universal object hierarchy |
| Legacy standard selection | Existing mechanism requires bounded integration verification | Keep token routing/capture/cleanup; general-table migration is deferred, not prerequisite |
| Native ownership helpers | Existing mechanism requires a bounded extension | `darwin::Descriptor` currently acquires captured duplicates only; private constructor does not provide open/adopt/accept. Add explicit concrete acquisition factories/owners with the first file/socket, preserving existing capture |
| Acquisition reservation | New mechanism required before first created/opened binding | Own reserved slot/resource capacity plus once-only commit/abort; scoped value initially, family claims composed explicitly |
| Operation admission | Introduce alongside first consumer | One scoped typed grant joins original binding, permitted action and native borrower; no relookup/per-call heap record |
| Retained operation records | Deferred until named future consumer | First overlapped transfer/carrier with an escaping request/buffer/notification, not pending kernel connect state alone |
| Resource quotas | New bounded accounting before first consumer | Count live + reserved binding/resource/native capacities, domain claims and draining owners; bounded staging. No generalized quota service |
| Namespace/share domain | Filesystem-specific; introduce with first ordinary open | Object identity, bidirectional sharing and import exclusion already matter to OPEN_EXISTING; no socket reuse |
| Connection state | Networking-specific; introduce with connect | Attempt incarnation, phase/directions and consumed error observation cannot be recovered by blindly requerying native state |
| Notification machinery | Deferred until named carrier | Event/message/IOCP/APC owns its delivery state; no queue for synchronous writes or select polling |
| Native result/effect values | Reuse concrete preservation shapes; extend per consumer | Preserve count/error/consumption locally, translate in guest API adapter; reject universal error mapper/journal |
| Guest memory access | Existing MEM checked APIs, consumer-specific adaptation | A qualification first; missing B is a precise external dependency for mutable/escaping profiles, not a service-local memory registry |
| Host policy | Introduce concrete profile admission with the consumer | Existing signals/capture retained; explicit roots and endpoint permission for newly exposed effects, no generic broker |
| Universal service locator/resource base/async engine | Rejected as premature abstraction | No initial consumer demonstrates need; it would mix Windows namespaces, semantic cleanup and unrelated memory/execution authorities |

Binding capacity and resource capacity are distinct: a closed binding can free
its slot while an admitted native borrower retains resource storage. Account
that retained owner separately. For the first profiles it normally ends before
the call returns, but the invariant must hold on failure and retirement paths.
Metadata allocation/preparation happens before publication/native effects where
possible; cleanup and commit must not unexpectedly allocate another record.

## Extensibility and performance

| Boundary | Width/platform classification and stress result |
| --- | --- |
| Internal identities, scoped settlement, concrete owner lifetime | Guest-width independent; mechanisms reusable without importing Windows semantics |
| HANDLE/pseudo/access/close and SOCKET/startup/error policy | Windows-specific; x86-32 needs qualified encoding/extension/layout, not replacement memory/core ownership |
| CRT fd/FILE state | Provider-specific; another CRT can choose different records and transfer semantics without changing native owners |
| Path namespace/sharing/transport | Guest-platform and resource-family policy; a hypothetical Linux guest has fd/open-description/errno rules, not Win32 access masks or Winsock startup |
| Native files/sockets/directory capabilities | Host-specific concrete mechanism; a future Windows host still uses guest identities and API adaptation rather than exposing native HANDLEs or pointers |
| Checked memory and EXEC admission | Existing shared authorities; guest ABI adapters select widths/endianness/layout; future platforms do not introduce competing maps or execution managers |
| Compilation/linkage | Existing runtime archive and service-catalogue boundaries; no new I/O archive, plugin loader or target registry required |

These are architectural stress cases only. They add no Windows x86, Linux guest,
Windows host or other host support. HOST owns platform capability selection;
ARCH/CPU own decoding, ABI and memory-order obligations. Use static
specialization for the current target rather than runtime virtual dispatch for
unimplemented backends.

| Cost source | Initial restraint and future measurement |
| --- | --- |
| Binding lookup/type checks | One indexed decode/type/grant lookup per admitted resource; benchmark cache/memory footprint and failure paths, not asserted speedups |
| Resource allocation/reference counts | Lazy bounded slots and stable typed storage; explicit live/pending/borrow counts, scoped borrows where lifetime permits; avoid a shared_ptr increment on every synchronous helper |
| Native retention | One owned descriptor per independent file open/socket; same-open duplication need not native-dup; measure transient acquisition and identity-pin pressure |
| ABI conversion | Direct field decoding/checked widths for selected layouts; no native layout casts; measure path/set conversion at realistic bounds |
| Staging | One bounded owned buffer per new synchronous call, existing 16 KiB stream behavior unchanged; measure copy/stack/resident cost before direct-pointer optimization |
| Sharing/cursor | Short per-object/domain metadata work, per-open serialization only; measure many independent occurrences and large alias sets before adding indices |
| Readiness | Bounded sets/temporary native inventory, no persistent reactor; measure conversion and syscall cost independently |
| Admission/cleanup | Scoped values and reserved capacity; no universal registry/queue; measure peak live+pending+draining counts and terminal latency |

No performance improvement is claimed from design. Consumer measurements must
separate native I/O latency from bridge/lookup/staging costs and retain correctness
and independent-reference gates. Optimize only demonstrated costs; no broad
locks, hidden repeated lookups, unbounded buffers/queues or native state shadow
without a semantic need.

## Invariant ledger

These consolidated invariants are canonical composition requirements where
applicable to the accepted D08 first-file profile. Their other-profile
applications remain proposed.
The individual source ledgers remain traceable in the two disposition matrices;
none is discarded because its consumer is deferred.

| ID | Required invariant | Principal source obligations |
| --- | --- | --- |
| IO-CI01 | Each occurrence/namespace/binding/resource/native owner has distinct scoped identity; reuse cannot retarget admitted work | IO-I01/02/05/12; IO-EI01; FS-I01/04/05; NET-I01/04 |
| IO-CI02 | Establish original identity and exact operation/acquisition authority before ending lookup exclusion | IO-I06/14; IO-EI13; NET-I03 |
| IO-CI03 | Storage retention grants neither new operation/publication authority nor MEM/EXEC access | IO-I03/07/15; IO-EI03/04/05 |
| IO-CI04 | Publication and semantic retirement have one ordering; pending acquisition commits or aborts once | IO-I08/15; FS-I02/03; NET-I05 |
| IO-CI05 | Live binding, pending publication, semantic cleanup, native drain and physical destruction remain distinct | IO-I03/04/11; IO-EI06; NET-I02/06/09 |
| IO-CI06 | One concrete native owner settles every acquired/duplicated/transferred capability exactly once, including unpublished success | IO-I04/08/11; FS-I02; NET-I06 |
| IO-CI07 | Every deferred guest access meets A or MEM B for its original operand, including scalars/stack safety | IO-EI03/04; FS-I08; NET-I11 |
| IO-CI08 | Native progress and externally committed effects survive later publication/notification faults; no replay | IO-EI07; FS-I07; NET-I07/13 |
| IO-CI09 | Native completion, cancellation, guest publication, notification, native ownership and retirement progress independently; each admitted native submission has once-only terminal settlement | IO-ED02; IO-EI02/06/08/09; NET-I10 |
| IO-CI10 | Guest execution/delivery uses current EXEC admission; safety cleanup needs no guest execution | IO-I07/09; IO-EI05/11/12; NET-I12/17 |
| IO-CI11 | Public terminal return follows settlement of all Forge-owned native obligations; internal terminal result permits no later guest execution | IO-ED09; IO-EI11/12; EXEC/RTP; NET-D14; NET-I17 |
| IO-CI12 | File object identity is pinned independently of path spelling; opens and duplicate bindings have distinct ownership meanings | FS-I01/04/05 |
| IO-CI13 | Bidirectional sharing includes pending claims and all participating aliases; effect-capable users retain required claims | FS-I04/05/06; FS §6.2 and model limits |
| IO-CI14 | Final identity registry removal precedes release of its last pin; no eternal dev/inode/fd cache | FS-I05; FS §2.2 |
| IO-CI15 | Create/import exclusion survives the pre-identity effect window and target cutoff until settlement | FS §5.1/§6.2; FS-G15, preserved as an unmodeled prerequisite |
| IO-CI16 | Readiness is not reserved capacity or terminal completion; connection/native error observation stays attempt-bound | IO-I13; IO-EI14; NET-I08 |
| IO-CI17 | Socket close/shutdown/directions, file sharing/cursor and provider buffer/close rules stay family-specific | IO-I11/13; NET-I02/09/13/18 |
| IO-CI18 | Native registration borrowers drain before descriptor reuse; queued stale identities cannot authorize delivery | IO-I05/10; IO-EI06/15; NET-I14 |
| IO-CI19 | Quotas account for live, reserved and still-retained obligations with no wrap or unbounded fallback | IO-EI10/11; NET-I15 |
| IO-CI20 | Host policy, guest rights and native permissions are independent; cooperative domains do not promise isolation | IO-I10/11/13; NET-I16 |
| IO-CI21 | No broad registry/process/MEM lock spans native blocking, guest callbacks or waits; progress cannot depend on sealed guest execution | IO-EI11/16; CONC progress; FS-I10; NET retirement |
| IO-CI22 | Evidence retains producer/source/observation identity and limitations; design validation never upgrades a native/model claim to production | IO-ED11; IO-V01; IO-K12/13; IO-EK12; FS-G14; NET-D15/NET-V13 |
| IO-CI23 | Capture actual native outcomes before cleanup, preserve output-field validity and distinct error domains, and translate by selected API/family/state; undefined output or ownership failure never becomes success | IO-EI14; FS-I11; NET-V14 |

## Verification gates

All **production** gates remain open. The IO.2a baseline record reports which
historical checks ran; it does not certify an unimplemented consumer. The source
IO-V01–13, IO-EV01–14, FS-G01–15 and NET-V01–14 gates all have individual
dispositions, including requirements broader than the first milestones.

| Gate | Required acceptance evidence / owner | Scope/status |
| --- | --- | --- |
| IO-G01 | Exact dependency package equality, historical producer restoration, applicable existing qualification and source-delta review | Historical checks recorded as passed with explicit restoration-helper limitation; INT2-D08 first-file architecture accepted, wider IO.2a scope pending. Acceptance supplies no new implementation or qualification evidence. |
| IO-G02 | Codec widths/high bits/sentinels/legacy route, family lookup, generation/slot exhaustion, invalid/foreign/retired grants and explicit interop | First binding consumer; source IO-V02 and native/translated ABI tests; OPEN |
| IO-G03 | Acquisition/duplication vs source close/target cutoff; capacity failures and once-only ownership; consuming/nonconsuming guest close; qualified native close/error ownership | First owned file/socket; IO-I14/15, IO-V04/13, FS-G13/14, NET-V01/02/07; OPEN |
| IO-G04 | Full A execution/embedding/content/stack audit and checked-copy tests; independent outputs, overlap, late write-realization exhaustion/effect preservation; otherwise MEM B | Every first synchronous consumer; IO-EV and NET-V06; OPEN. B absent, not an assumed prerequisite for proven A |
| IO-G05 | Same-carrier potentially blocking admission, Busy host close, no broad locks/callback dependency, native finish before public terminal result on all outcomes | EXEC/RTP/consumer integration; OPEN; no latency or cancelability claim |
| IO-G06 | Bounded UTF-16/path corpus, drive roots, case/spelling/collision, type/no-follow and namespace actor profile on selected APFS | First file path consumer; FS-G01/09 applicable subset; OPEN |
| IO-G07 | Object identity/aliases, independent and same-open cursor relationships, bidirectional pending/live sharing, registry-before-last-pin removal and native-effect claim retention | First ordinary file plus duplication extension; FS-G14; OPEN |
| IO-G08 | Existing import overlap in both directions; unidentified creation vs import/cutoff; name intent, publication failure and retained external create effect | FS-G15; import exclusion before opt-in FS, creation-specific schedules before CREATE_NEW; OPEN |
| IO-G09 | Preserve legacy tokens/capture/signal/flush/fault cleanup; provider fd/FILE ownership; Winsock balance/epoch/isolation and WSA/Win32 cell alias | Each corresponding consumer; RTP/NET-V08; OPEN for new integration, current behavior separately source/test verified |
| IO-G10 | Catalogue signature/ABI layout, signed widths, exact output/probe/error order, independent count/address/option binding, partial effects and unsupported/quota diagnostics | CPU/API/MEM consumer fixtures; no new instruction claim without CPU-D9; OPEN |
| IO-G11 | TCP pending/success/refusal, native SO_ERROR consumption/latch and repeated guest observation, restricted select cardinality, actual option widths, short transfer/EOF/half-close | NET-V03/06/12/14 selected TCP scope; OPEN |
| IO-G12 | Accept private ownership, inherited guest mode/options, endpoint/policy output and publication failure peer effects | NET-V02/09/10; server milestone; OPEN |
| IO-G13 | UDP zero/truncation/datagram/source-output semantics plus selected ICMP asynchronous-error reporting/consumption/readiness | NET-V04/14; UDP milestone; OPEN and not bypassed by controlled-peer success |
| IO-G14 | Named blocking/retained consumer's MEM grant, native terminal/cancel arbitration, bounded retention/drain, carrier-specific notification and EXEC delivery | IO-EV future gates, NET-V05/11 and carrier gates; DEFERRED, not a TCP/file prerequisite |
| IO-G15 | Each deferred filesystem family's named FS-G01–15 prerequisites, including destructive dispositions/append/deletion/mapping/durability | DEFERRED outside its explicitly selected first-profile subset |
| IO-G16 | Additional guest width/platform, host backend, shared-memory access or concurrent guest execution qualification by owning tracks | ARCH/HOST/CPU/CONC/MEM; DEFERRED; no new supported target |
| IO-G17 | Measure binding/type/storage/borrow/staging/share/readiness and terminal costs with representative concrete consumer | Measurement obligation at introduction and before optimization; no speed claim or architecture-only performance gate |

The [walkthroughs](research/guest-io-reconciliation/consumer-walkthroughs.md)
challenge these contracts end to end. The
[readiness and handoff ledger](research/guest-io-reconciliation/readiness-and-handoffs.md)
assigns missing capabilities to their existing owners, recommends implementation
ordering and isolates maintainer acceptance choices. It deliberately stops
before a full IO.2b task backlog.

<a id="int2-proposed-first-file-acceptance-scope"></a>
<a id="int2-first-file-acceptance-scope"></a>

## INT.2 accepted first-file scope

**Accepted contract: INT2-D08; INT-R008.** The maintainer approved the bounded
first-file portions of MD01–MD07 and MD11–MD13 below on **2026-12-09 (EST)** in the
[explicit approval](https://github.com/RecastIR/forge/pull/97#issuecomment-7572871576).
The [INT.2 decision register](research/architecture-integration/int2/decision-register.md)
records conditions, exclusions and remaining obligations. This supersedes the
earlier all-pending status only for the stated portions and corresponding IO-A
contracts. The
[reviewed earlier recommendation](https://github.com/RecastIR/forge/blob/9d5c1b6a19c83015917cdc4da493b66acdd75c69/docs/guest-io-architecture.md)
preserves its rationale and provenance. Original IO/FS/NET research and failed
observations remain unchanged. Acceptance closes none of IO-G02–IO-G17.

| Existing maintainer choice | Corresponding IO-A scope | INT.2 disposition |
| --- | --- | --- |
| MD01 namespace/budgets | IO-A02/A03, first files only | Accepted: ordinary HANDLE portion, existing legacy tokens and typed/incarnation/exhaustion requirements. SOCKET allocation is deferred to its consumer; do not allocate a general table merely for future symmetry. Limits remain milestone policy. |
| MD02 filesystem profile | IO-A11/A12/A13, FS-P1 only | Accepted: local case-insensitive APFS, explicit mapped drive-absolute bounded ASCII paths, ordinary regular files, read-only OPEN_EXISTING first. CREATE_NEW/destructive opens remain separate. |
| MD03 synchronous blocking | IO-A08 and applicable IO-A21 synchronization | Accepted: initiating-carrier eventual-return execution, no hard latency/cancellation guarantee, close BUSY until settlement. Regular file access is not assumed nonblocking. |
| MD04 sharing/imports | IO-A12/A15/A19, first-file obligations | Accepted: cooperative domain, bidirectional pending/live share checks and conservative captured-stream overlap exclusion from the first open. No claims over unrelated host processes or unidentified external aliases. |
| MD05 cursor | IO-A14, ordinary-file cursor boundary | Accepted: one explicit 64-bit cursor per private ordinary open with positioned I/O; same-open duplication shares it when added, independent opens do not. Existing captured streams keep their native position contract. |
| MD06 ownership | IO-A04/A05/A06/A07, preserving IO-A01 owners | Accepted: scoped acquisition/publication reservation and operation grants, separate semantic/native obligations and exactly-once release; no persistent async record for a synchronous call. |
| MD07 memory | IO-A09, first-file A/B admission | Accepted: whole-call stability A plus owned bounded staging only for a consumer that qualifies A; otherwise require MEM B or reject before admission. Staging alone never authorizes later guest output. |
| MD08 Winsock/error | IO-A16 | Independently pending; not a file prerequisite. Preserve existing guest error ownership. |
| MD09 TCP/readiness | IO-A17 TCP portion and IO-A18 | Independently pending; no socket transport or general readiness engine required for files. |
| MD10 UDP sequencing | IO-A17 UDP milestone | Independently pending; not an architectural dependency of files or a mandatory project-wide total order. |
| MD11 outcomes/effects | IO-A20, first files only | Accepted: scoped captured native outcomes and API-specific error/output precedence, preservation of partial external effects and explicit unsupported/exhaustion channels. |
| MD12 terminal guarantee | IO-A22, first-file settlement | Accepted: scoped file/native/provider settlement before public terminal completion; retain no guest reentry after seal and [EXEC's accepted cleanup/integrity contract](runtime-architecture.md#int2-accepted-completion-and-retirement-contract). Unknown settlement cannot be reported as successful retirement. |
| MD13 infrastructure | IO-A23/A24, actual first-file needs | Accepted: only mechanisms required by the actual file consumer; preserve component ownership and both runtime archives. No general provider/service/resource framework. |

The concrete first translated chain remains
`CreateFileW(OPEN_EXISTING, GENERIC_READ)` → bounded synchronous `ReadFile` →
`CloseHandle`, with the canonical 64 KiB maximum transfer and explicit supported
flags/path/sharing domain. It still needs typed binding/resource storage,
native acquisition, FS object/share/cursor ownership, path admission and
translated service/ABI support. These are implementation obligations under the
accepted contract, not a reason to reopen all IO architecture. The contract
itself implements or qualifies none of this chain.

A must cover the entire native call, output copy and embedding interval:
no conflicting host/lender mutation, no guest reentry/callback, stable stack/
mapping/content authority and valid independent output bindings. Current
single-chain execution by itself is not that proof. If the original identity
cannot remain authoritative through access, MEM B is required. Native
success followed by output-realization failure preserves actual effects/count
facts; do not replay the read, reset a cursor, or fabricate successful copyback.

General guest threads, scheduler, retained asynchronous operations, cancellation
engine and general provider framework are not prerequisites. Actual gates remain:
IO-G02 typed/exhaustion admission; G03 acquisition/settlement; G04 memory A/B;
G05 terminal behavior; G06 paths; G07 identity/sharing/cursor; G08 captured overlap;
G09 provider/stream preservation; G10 ABI/partial effects, plus applicable
G16/G17 integration/performance obligations. Native reference and translated
target evidence must cover EOF/short reads, invalid bindings/rights, unsupported
paths, late publication failure, alias/output ordering and terminal cleanup.
