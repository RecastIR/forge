# Guest I/O execution, retention, cancellation and completion

## Status and recommendation

**IO.1b — architectural research and experimental qualification. All IO.1b
decisions and invariants below are proposed pending IO.2a architectural
reconciliation and maintainer acceptance.**
Merging the research does not adopt an asynchronous subsystem or admit a new
Windows API. Windows x64 on macOS ARM64 remains the only implementation target.

Recommend **operation-specific execution with explicit retained obligations**:
keep the existing small synchronous path, and require independently owned
operation state only when work, publication or notification outlives its caller.
Bind that state to the admitted resource incarnation, obtain buffer/access
authority from MEM, and admit every later guest action through EXEC. Cancellation
is a request; native terminal completion, guest-visible result publication,
notification and reclamation have distinct conditions. Several Darwin mechanisms
may serve different resource families without a universal scheduler or operation
interface.

**Synchronous filesystem research and implementation need not wait for an async
engine.** A bounded synchronous open/read/write/seek/close profile needs correct
resource resolution, original-binding memory authority, blocking discipline,
native errors, partial-effect accounting and cleanup. Every deferred memory
operand must satisfy the [minimum synchronous memory contract](#54-minimum-synchronous-deferred-memory-contract),
even when native work uses host-owned staging. It does not need IOCP, APCs,
worker pools or heap-allocated per-call operation records.

### Evidence and baseline

The audited baseline is
[`2f27727a35f56a1d9977e38c3af7a4a58bffe594`](https://github.com/RecastIR/forge/commit/2f27727a35f56a1d9977e38c3af7a4a58bffe594),
the latest `main` fetched when this task began. It contains merged
[IO.1a/IO.1a.1, PR #61](https://github.com/RecastIR/forge/pull/61). Its research is
an available input, while IO-D01–IO-D16 remain proposals under that report's own
status. Later independent MEM, CPU, FS and RTP work is not silently incorporated
into this audit. IO.1b.1 starts from research revision
`157c745e3676e139b99261bb7104b8304ce0cf02` and clarifies the existing authority
requirements without moving that production baseline. The separately inspected
FS.1 proposal and its exact revision are recorded in the
[handoff reconciliation](#fs1-synchronous-handoff-reconciliation).
The follow-up integrates main at `b2a44e51a89b0093dcbe1584e7ca401eb0993846`
(MEM.2a.3) while preserving that audit baseline. Its revised page-state and
realization contracts were checked for consistency with §5.4; staged realization
identities grant no retained I/O access. The [validation record](guest-io-qualification/validation.md)
separates this reconciliation from production execution qualification.

| Evidence class | Meaning and authority |
| --- | --- |
| Current implementation | Source inspection at the audited revision; [complete audit and source identities](guest-io-qualification/source-audit.md) |
| Established input | Existing [MEM](../guest-memory-architecture.md), [EXEC](guest-execution-state-research.md), [CONC](concurrent-guest-execution-research.md) and [RTP](../runtime-provider-architecture.md) responsibilities; each retains its own adoption status |
| Documented/source-audited platform behavior | [Windows contracts](guest-io-qualification/windows-contracts.md), [Darwin mechanisms](guest-io-qualification/darwin-mechanisms.md) and their pinned inventories |
| Native observation | A retained platform-specific receipt with stage-aware integrity and observation validation in the [qualification record](guest-io-qualification/README.md); success under a named predicate remains distinct from a valid historical semantic failure |
| Independent model | A bounded candidate protocol, not Windows behavior or production correctness; [model scope](guest-io-qualification/lifecycle-model.md) |
| Proposed / unresolved | Recommendations and named consumer gates in this report; no implied production support |

The evidence ledger distinguishes producer history, present source applicability
and actual platform qualification. Native results do not establish execution of
these APIs through Forge. A Linux model never substitutes for Windows x64 or
Darwin ARM64.

## 1. Current foundation and missing guarantees

The [implementation audit](guest-io-qualification/source-audit.md) traces ABI
adaptation, current-invocation admission, standard-handle lookup, checked guest
buffers, native output, errors, effects and terminal cleanup. The useful current
properties are:

- One managed RUNNING occurrence pins its Windows state until the synchronous
  run ends; the host lifecycle mutex is released before guest entry.
- `WriteFile` accepts only the captured standard-output subset and rejects a
  nonzero `OVERLAPPED`. Its 16 KiB staging array is local to the adapter; native
  writes can block after checked guest copying releases the instance mutex.
- Darwin owners close their own descriptor duplicates. Host originals and signal
  policy remain owned by the embedding host. Partial writes retain their effects.
- Checked copies preflight and transfer under core's instance mutex. The existing
  `GuestBuffer` borrows a synchronous invocation and its fault slot; it cannot be
  retained by a worker after the adapter returns.
- CRT streams own provider-specific buffers and state. Accepting bytes into a
  CRT buffer differs from transferring them to the native endpoint.
- Internal terminal result publication ends guest execution. Native stream drain
  and descriptor retirement precede the public process result. General detached
  operations, async guest publication, callbacks from arbitrary threads and
  cancellation do not exist.

These restrictions explain current safety; removing them hypothetically is not
a demonstrated defect in the supported implementation. A retained operation
would need independent resource, buffer, execution and notification ownership.
It cannot extend the lifetime of a stack reference by copying its pointer.

## 2. Identity and authority

### 2.1 One admitted operation is its own identity

**Proposed IO-ED01:** an operation that survives the initiating call has a stable,
process-qualified internal identity. It may initially be the identity of a
uniquely owned record; a numeric ID is needed only for lookup, routing, tracing
or reuse detection. If stored slots are reused, their incarnation changes without
wrapping into a live identity. A synchronous operation whose identity never
escapes can remain a scoped value and need not allocate or issue a global ID.

| Identity | Why it cannot substitute for operation identity |
| --- | --- |
| Guest handle value | May close or be reused; one handle can have several operations |
| Resource object | Many operations share it, with different admission and cancellation states |
| Native descriptor | Reusable integer; duplication shares underlying open-file state rather than creating operation identity |
| Data-buffer guest VA | Can be remapped; multiple operations can legitimately use distinct parts of one allocation |
| Guest `OVERLAPPED` address | API matching key, ABI value and caller-owned storage; not an independently retained native request |
| Initiating guest thread/invocation | Cancellation or APC routing scope; work can have a different terminal lifetime |
| Native worker/thread | Execution mechanism, potentially shared by many operations and unrelated to guest thread identity |

At admission bind the original resource/entry incarnation, operation kind and
access grant, guest process/thread identities relevant to policy, buffer and
metadata bindings, publication policy and native completion context. Install
retained native context **before** a submission mechanism can call back or
complete inline. A submit return and a completion callback must not both acquire
the same terminal-settlement obligation.

Guest API selectors stay guest-defined. `CancelIoEx(handle, overlapped)` may
look up the currently admitted operations matching those guest arguments, but
the native cancel token must thereafter name the selected operation, not a later
reuse of either integer/address. A delayed native event carries an internal
operation incarnation. An IOCP packet's guest `OVERLAPPED` address remains a
guest-visible scalar payload; delivering that value is not permission to
dereference the current mapping at that VA.

### 2.2 Ownership and authority matrix

| Concern | Owner/retention | Admission authority | End of obligation |
| --- | --- | --- | --- |
| Resource storage | Existing resource/native RAII owner, retained by an admitted operation where required | Guest family admits the specific operation under lookup/close ordering | Native users and family cleanup obligations end; no late integer lookup |
| Operation record | Submitting owner, then explicit pending/native/retirement owner | Process/resource admission plus selected API policy | Native access, publication disposition and owned notification obligations are all settled or explicitly transferred |
| Guest backing bytes | MEM's storage owner and its explicit external retention contract | MEM authorizes each guest read/write separately | Last permitted native use ends; backing can remain retained after a guest view disappears |
| Guest data/result/metadata binding | MEM identities and operation binding ticket; never a service-local address map | MEM validates current mapping/access/incarnation at an admitted publication point | Published, rejected or suppressed under the selected policy |
| Guest context/code storage | Existing EXEC/process/artifact owner retained as required | EXEC decides whether the continuation or callback may execute | Last admitted use ends; retention never bypasses terminal cutoff |
| Native request | Host-specific operation owner, including native buffer and cancellation state | Selected native mechanism's submission contract | Its actual terminal acknowledgement and final native callback return, not just cancel acknowledgement |
| Event signal/IOCP/APC obligation | Guest-platform queue/event/callback policy; can transfer to a smaller delivery record | Correct resource/thread/process route, ordering and live delivery admission | Delivered, coalesced, suppressed or abandoned as that guest policy permits |
| Provider integration | Runtime occurrence owns FILE/descriptor/buffering/error policy | RTP's coherent state domain and platform operation boundary | Provider/native cleanup can finish without a guest callback |

No new manager becomes authoritative for MEM ranges, EXEC state or resource
closure. An operation index is a derived route to an owned operation; it is not
a second owner of those domains.

## 3. Proposed lifecycle and settlement

### 3.1 A one-shot operation's execution path

This diagram describes the execution dimension of the initial Windows one-shot
consumer. It does not impose notification ordering or turn cancellation into a
terminal state.

```mermaid
flowchart TD
    Prep["Private preparation"] --> Admit["Resource and memory admission"]
    Prep --> Reject["Reject and settle private ownership"]
    Admit --> Reject
    Admit --> Submit["Native submission"]
    Submit --> Pending["Pending native work"]
    Submit --> Terminal["Native terminal outcome"]
    Submit --> NoWork["Proven rejection before native admission"]
    Pending --> Terminal
    NoWork --> Reject
    Terminal --> Settle["Settle native ownership once"]
```

Preparation allocates native context, quota reservations, required staging and
any terminal-path bookkeeping that cannot safely fail later. Admission binds
resource identity/authority and MEM-issued bindings while their mutation
exclusion is held. Submission can complete inline, become pending, reject
without native work, or fail after observable effects. Each API/host adapter must
classify these cases explicitly; `FALSE`, `-1`, or a single error category is
not a universal admission classifier.

Native terminal outcome records actual status, bytes/progress and irreversible
effects. Terminal native callbacks can still borrow a context while reporting
that outcome; the owner must wait for the mechanism's final access/return before
freeing it. Claiming the terminal outcome twice is rejected or recognized as a
duplicate event. Ignoring a duplicate must still release any ownership carried
by that event according to the host mechanism's contract.

### 3.2 Orthogonal dimensions

| Dimension | States/obligations | Required relation |
| --- | --- | --- |
| Execution | Preparing; admitted; submitted; pending; native terminal | Exactly one terminal outcome for each admitted native one-shot request, including completion inline |
| Cancellation | Not requested; requested; acknowledged/accepted or not matched/not cancelable | Can race any execution state; acknowledgement neither selects the final outcome nor releases memory |
| Guest publication | Not due; eligible; published; rejected/suppressed; carrier-deferred | Requires that carrier's result-availability rule and fresh MEM/EXEC admission; rejection cannot erase native effects |
| Notification | Zero or more route-specific obligations, each created/queued/delivered/coalesced/suppressed/abandoned | Cardinality, ordering, target and disposition belong to guest/API policy |
| Native ownership | Buffer/request/descriptor/context borrowers outstanding or quiescent | No release while native code or a kernel operation can still access them |
| Final retirement | Open obligations or fully settled | All owned obligations discharged or explicitly transferred; no cycle through guest delivery |

```mermaid
flowchart TD
    Terminal["Native terminal outcome"] --> Native["Native access quiescent"]
    Terminal --> Policy["Guest completion policy"]
    Policy --> Publish["Publish or reject result"]
    Policy --> Notify["Create route-specific obligations"]
    Notify --> Delivery["Deliver or settle notification"]
    Native --> Retire["Final operation retirement"]
    Publish --> Retire
    Delivery --> Retire
```

The diagram deliberately has no universal arrow between publication and
notification creation/delivery. An event-based one-shot profile may publish
before signaling; IOCP has separately documented status/dequeue behavior; an
APC can remain queued after native work is done. The independent model selects
one strict publication-before-notification order to test ownership. It does not
qualify every carrier's ordering. For a future multishot request, progress and
per-shot publication can occur before the subscription terminates; a single-shot
state machine cannot silently define that interface.

An operation can transfer a notification obligation to a compact carrier-owned
record and release heavy buffers earlier if its guest contract permits. That
record still needs an accountable owner and correct target identity. Suppressing
an obsolete callback is not permission to skip its native cleanup.

## 4. Windows semantics that constrain the design

The [Windows supplement](guest-io-qualification/windows-contracts.md) contains
the API-by-API assessment and a
[pinned Microsoft/Wine source inventory](guest-io-qualification/windows-sources.json).
Microsoft documentation is the public authority. Wine illustrates separable
mechanisms at its pinned revision; it is not a replacement Windows oracle.

### 4.1 Execution and result carriers

| Mode/route | Architectural requirement | Qualification boundary |
| --- | --- | --- |
| Synchronous immediate/nonblocking | Return the observed result without inventing pending work; a short transfer may be a valid terminal outcome | IO-O01 covers a seeded synchronous read/write; `PIPE_NOWAIT`, files and Winsock need their own profiles |
| Synchronous blocking | Preserve the native continuation and valid native operands; release short registry/access scopes before blocking unless MEM explicitly grants authority through that native use | Existing Forge writes stage bytes before blocking; retained direct access needs its own reviewed contract |
| Overlapped immediate | Native work may already be terminal while notification ownership remains | IO-O08 distinguishes ordinary immediate IOCP delivery from skip-on-success suppression |
| Overlapped pending | `ERROR_IO_PENDING` admits retained work and requires later terminal settlement | Empty byte-mode named pipe plus pending queries establishes IO-O02's state |
| Proven pre-admission failure | Release private native state and retain required guest output/error effects | IO-O09 is only a denied write to a read-only endpoint |
| Partial effect then warning/error | Record actual progress; no generic rollback or no-notification inference | Message-mode `ERROR_MORE_DATA`, pending writes and file/device partial errors remain consumer gates |
| Event completion / result queries | Event signal is not result identity; incomplete/timeout/alertable interruption differs from completion | IO-O02/03/07 cover bounded event/result-field cases |
| Ex APIs / APC | Completion routine follows initiating guest thread and alertable-wait semantics; native callback thread is not a guest carrier | Documented/source-audited; native APC/thread-exit behavior remains unqualified |
| IOCP | Distinguish a failed completed operation with non-null pointer from a dequeue timeout with null pointer; keep payload/key/operation identity | IO-O06/08/09 qualify a bounded pipe profile, not queue fairness or general IOCP support |

There is **no single inferred instant for every guest result field**. The IOCP
overview relates status-block visibility to dequeue, with an exception for
synchronous error; event-oriented contracts describe completed result fields.
IO-O03/07 inspect `Internal`/`InternalHigh` only after event-only completion.
IO-O08 checks packet results. Production IOCP must separately qualify status
publication before/after dequeue rather than reuse the event ordering by
assumption. [Windows completion assessment](guest-io-qualification/windows-contracts.md#completion-is-a-set-of-obligations)

Notification modes also prevent a universal one-notification rule. Ordinary
immediate successful overlapped I/O normally still queues a port packet;
`FILE_SKIP_COMPLETION_PORT_ON_SUCCESS` suppresses it only when the request
returns immediate success. Pending completion still queues a packet with that
mode. The low bit on a valid `hEvent` suppresses that operation's port packet.
`FILE_SKIP_SET_EVENT_ON_HANDLE` concerns the implicit file event, not a supplied
event. Ex APIs use their completion routine and ignore `hEvent`. The selected
fixtures cover only the declared subset of these routes. [Notification matrix](guest-io-qualification/windows-contracts.md#notification-policy-matrix)

### 4.2 Cancellation and cleanup

| Request/trigger | Matching scope | What it does not establish |
| --- | --- | --- |
| `CancelIo` | Calling guest thread's matching operations on the handle | Cancellation of another guest thread's work or native-worker ownership |
| `CancelIoEx` | Calling process, selected handle, optionally matching `OVERLAPPED` | Terminal completion, successful transfer rollback or permission to free metadata |
| `CancelSynchronousIo` | Selected thread's synchronous I/O | Reliable targeting by a reusable native worker thread or prompt stop |
| Last resource closure | Guest family/API-specific cleanup boundary | A universal native close/cancel/drain rule |
| Initiating-thread exit | API/carrier-specific; documented IOCP distinction matters | Automatic destruction of every operation initiated by that thread |
| Process retirement | Guest admission cutoff plus explicitly owned native retirement | Permission to terminate the host process, free pending buffers or execute cleanup guest callbacks |

An acknowledged cancellation can lose to successful completion or another
failure. `ERROR_NOT_FOUND` does not mean a previously admitted operation's
resources can be reclaimed without observing its completion. Bulk cancellation
also races new admission unless their scope and ordering are coordinated.
IO-O04/05 exercise accepted, late and racing cancellation for the local pipe
profile; they do not qualify driver-wide guarantees. [Cancellation assessment](guest-io-qualification/windows-contracts.md#cancellation-and-retirement-scopes)

### 4.3 Bounded waitable family: events

Manual-reset events retain signal state until reset; auto-reset signals release
one waiter and are consumed rather than counted as a queue. Multiple references
name one event state. A wait timeout settles that wait attempt, not the related
I/O. A correct future wait must atomically decide between observing/consuming
signal state and becoming registered, avoiding lost wakeups; timeout and signal
race to one wait result under the event/wait owner's synchronization.
These internal protocol requirements do not select a general dispatcher.
[Event and wait contracts](guest-io-qualification/windows-contracts.md#events-and-waiting)

Wait admission retains the target identity, ends conflicting execution/memory
authority, and releases low-level locks before blocking. Wakeup checks EXEC
before returning to guest code. An event remaining alive is not permission to
resume its retired waiter. Closing the exact handle while a Windows wait is
pending is documented as undefined; this report imposes native safety and no
specific Windows winner. IO-O07 checks shared state and reset/consumption only,
not close-during-wait behavior, fairness or multi-wait dispatch.

## 5. Guest memory and retained buffers

### 5.1 Candidate comparison

MEM remains the only authority over allocations, backing, views, permissions,
stack metadata, mutation completion and reclamation. A production I/O retention
contract is not implemented by the current backing records, which still borrow
their owners' byte storage. An I/O component cannot create a second guest map or
extend current instruction-scoped borrows into pending-operation leases.
[MEM authority and backing](../guest-memory-architecture.md#required-distinctions)
· [Current source audit](guest-io-qualification/source-audit.md)

| Candidate | Appropriate consumer | Safety/compatibility condition | Cost and limit |
| --- | --- | --- | --- |
| Scoped direct access | Bounded synchronous nonblocking native use with a MEM-approved contiguous span | Actual native access finishes inside the granted scope; no callback or mutation-capable re-entry; does not extend an instruction borrow across an arbitrary block | Can avoid copies; fragmented/marked/unaligned buffers need fallback; current general borrow API remains planned |
| Retained backing | Native use beyond the call where MEM has explicit lifetime ownership and external-access rules | Keeps old bytes alive; does not keep their guest mapping or permission valid. Retained aliases require the same content/event authority as other users | Retained bytes and bookkeeping remain charged; cannot infer lifetime from BackingId alone |
| Pinned guest mappings | A specific API genuinely requires mapping stability and MEM can defer/refuse conflicting mutations safely | Distinguish storage pin, guest mapping pin and OS physical-page pin. Recommit/revoke and forward progress must meet MEM contracts | Delays or rejects mutations, may hold large native pages and cause exhaustion; no universal pinning |
| Host-owned staging | Native work can proceed against isolated storage, with publication at an admitted guest boundary | Writes snapshot only the permitted source extent; reads copy back only actual transferred bytes to the original admitted incarnation. Metadata is separately checked | Copy/allocation costs and peak retained bytes; snapshot timing must match the selected valid guest contract |
| Deferred checked access | Native work needs no guest buffer until a later step, or completion publishes staged data | Revalidate identity **and** access, not only the numerical address; preserve operation binding and required effects | Extra checks; cannot recover already consumed external data or silently write a replacement mapping |
| Hybrid policy | Different resource/operation/size paths need different tradeoffs | One MEM authority and one explicit policy per path; fallback must preserve API behavior | More branches/testing; choose only where a consumer and measurements justify it |

**Proposed IO-ED04:** preserve current bounded copies for current output and use
MEM-qualified short borrows where a later synchronous consumer demonstrates
their safety. For the first genuinely retained consumer, compare bounded staging
with a concrete MEM retention grant. Stage where long native access would
otherwise violate revocation or lifetime guarantees; do not prescribe staging
for every operation. Filesystem support does not require making this future
retention decision universally.

### 5.2 Reads, writes and mutation

A native read modifies its destination; a native write consumes its source.
Staging separates native access from guest mapping lifetime, but source snapshot
and destination copyback are themselves guest memory events. They need the
same CPU/CONC ordering and access semantics as other guest-visible events.
Chunking can change when bytes are consumed or published, so its boundaries
require the chosen API's contract, not just a convenient host buffer size.

Valid Windows callers must keep their buffers and operation storage alive and
meet the documented restrictions while pending. A violating guest still cannot
cause host use-after-free. Native context, buffer capacity and addresses are
validated before submission and remain host-owned through the last native use.
Unsupported or invalid guest lifetime behavior may be rejected or terminate the
managed run under an explicit policy; it must not become host memory corruption.
[Windows buffer requirements](guest-io-qualification/windows-contracts.md#buffer-and-abi-consequences)

| Guest action while work remains pending | Required proposed treatment |
| --- | --- |
| Mutate a write source / read destination | Document the caller obligation and chosen snapshot/direct semantics; do not let host C++ data races become the guest memory model |
| Protect a range | A direct retained access cannot continue under revoked guest authority merely because bytes remain allocated. End that access, mediate it or reject/defer the mutation under a reviewed MEM contract |
| Unmap/release and remap at the same VA | An old completion retains original allocation/view/backing and operation-binding identities. It cannot re-resolve the integer into a new allocation |
| Reuse `OVERLAPPED` inside the same allocation | Mapping identity alone is insufficient. Bind active submissions to a separate operation incarnation; a new admitted binding invalidates old publication eligibility. Unannounced in-place object-lifetime replacement cannot be detected from VA/backing identity alone |
| Retire originating stack/thread | Current stack marks and invocation ownership do not admit later worker stores; use an explicitly qualified async publication path or reject that buffer profile |
| Retire process | Close publication/execution admission; native work can retain only explicitly owned isolated state, never an expired stack or borrowed occurrence pointer |
| Partial transfer then error | Preserve the external effect and exact valid prefix; copyback/publication failure cannot undo it or justify replaying the operation |

The in-place metadata case is a real boundary: this research does not propose
tracking every guest store as a C++ object-lifetime event. For valid callers,
documented lifetime rules plus operation binding identify the submission. For
invalid early reuse, the safety floor is isolated native metadata and no
publication through a superseded binding. Comprehensive detection of arbitrary
guest misuse is not claimed. Each API consumer must define which invalid cases
it rejects and qualify valid reuse after the appropriate completion boundary.

Current MEM's **revocation-before-success** and initial bounded-refusal policy
for recommit over still-borrowed backing remain intact. An operation cannot hold
mapping authority while waiting for a guest thread that needs to revoke that
same authority. Pinning may therefore require a new reviewed MEM capability;
storage retention is not an escape from that decision. [MEM mutation and reuse](../guest-memory-architecture.md#mutation-transaction-contract)
· [CONC authority/lifetime separation](concurrent-guest-execution-research.md#51-four-independent-obligations)

A future MEM-issued external/device access grant could have a lifetime distinct
from a CPU-visible view's permissions. Such a grant would need explicit
backing-relative bounds, mutation and revocation semantics. This report neither
assumes that capability already exists nor makes a Windows `VirtualProtect`
race follow a universal cancel rule. It preserves the requirement that every
actual native access has the specific authority MEM agreed to grant.

Alignment also stays explicit. A Windows unbuffered request's sector alignment,
the guest ABI layout, MEM's guaranteed native alignment, Darwin's host page size
and a native AIO buffer requirement are different facts. The current architecture
does not establish universal guest/native address congruence. A bounce buffer
may satisfy a native alignment requirement without changing guest accessibility;
its size/ownership must be charged and its copy semantics qualified.

### 5.3 Bounded retention and publication failure

Before admitting pending work, reserve limits for operation records, native
requests/descriptors, staging or retained backing bytes, and notification queue
entries. Charge live retention after cancellation and after guest cutoff until
actual release. Limit queues as well as workers. Keep arithmetic overflow-safe;
capacity exhaustion rejects new work with the selected API/runtime outcome and
does not mutate an already admitted operation.

If native effects complete but result publication is rejected, settle the native
outcome and retain required diagnostic/effect information. The platform policy
chooses the guest-visible disposition if guest execution is still possible;
otherwise retirement suppresses obsolete guest actions. Never report a successful
guest publication that did not occur, restart an already committed transfer, or
invent a Windows error for a host ownership failure. Output counts, data and
metadata may have different API-defined fault ordering; the model's paired
publication preflight is a candidate safety protocol, not a universal Windows
transaction rule.

### 5.4 Minimum synchronous deferred-memory contract

This requirement applies when a memory access occurs after initial admission,
including later accesses inside one synchronous service call. A native call
need not outlive the initiating invocation to create an identity hazard:

1. Guest destination X is admitted as allocation/view A.
2. Native work proceeds using owned staging while the guest-memory access scope
   is no longer held.
3. A is revoked or replaced and X now names unrelated allocation/view B.
4. Native completion attempts to publish its result.

A fresh writable-range check at X would establish B's current access, not the
operation's right to publish into A. **Publication into B is prohibited.** The
same reasoning applies to count/status/metadata fields and to later chunks of
a write source. Process retention, resource retention and successful
numeric-address validation are independent of this obligation.
[IO.1a memory boundary](guest-resource-architecture.md#92-preserve-one-memory-authority)
· [EXEC retained destinations](guest-execution-state-research.md#62-blocking-and-retained-operations)

Before admitting each synchronous operation, select and qualify one of these
approaches for every deferred operand:

| Approach | Minimum admission and use contract |
| --- | --- |
| **A. Verified whole-call stability** | The admitted managed-execution and embedding contract excludes conflicting allocation, backing, view and permission mutations, together with relevant content mutations, throughout the actual service operation: admission, all input snapshots, native execution and final output publication. The operation's own defined writes remain ordered by its API contract. Verify the complete service/re-entry/host-mutation surface; do not infer exclusion from a single guest thread or an object pin. |
| **B. Identity-bound checked access** | MEM supplies an admitted operation binding or equivalent capability for the original relevant allocation/view/backing incarnation, extent and authorized access. At each deferred access, MEM revalidates that binding and all current applicable authority under its synchronization contract, including applicable stack/execution-safety metadata. Validation and actual access participate in the same mutation ordering; a separate check followed by an unprotected store is insufficient. |

This is a requirement on a first consumer, not a new production capability or
a choice of representation. It prescribes neither a service-owned range table,
a numeric ticket layout nor a universal lock/lease. If the selected profile
cannot establish A and MEM does not supply the required B contract, that profile
is not admitted. Existing instruction- or copy-scoped access is not silently
extended to cover the entire service. MEM keeps revocation-before-success,
backing-retirement and scoped-pointer authority.
[MEM preserved contracts](../guest-memory-architecture.md#contracts-preserved-through-mem2-and-mem3)
· [MEM current guarantees](../guest-memory-architecture.md#current-guarantees)
· [CONC's separate obligations](concurrent-guest-execution-research.md#51-four-independent-obligations)

**Mapping stability and content stability are separate.** Retaining the same
allocation and its backing does not prevent another admitted actor from changing
its bytes; keeping a process RUNNING does not, by itself, constrain an embedder's
lent storage or every possible service/callback. Conversely, copying an input
snapshot into owned native storage ends that snapshot's dependence on later
guest content changes, but does not settle the binding/content policy for
future chunks. The selected policy must identify which actors and mutations
are excluded, which bytes are snapshotted when, and which permitted changes
are observable. Broader concurrent content semantics require CPU/CONC/MEM
qualification; host C++ data races are not an implementation of those semantics.

| Synchronous operand | Required binding, access and effect contract |
| --- | --- |
| Read destination | Native staging is owned through the last native use. Publish only the actual valid transferred prefix into the original admitted destination under A or B. Staging protects native storage; it does not authorize guest copyback or retarget it after remap. |
| Write source | Declare snapshot timing and the mutation policy for the actual consumed extent. A whole-request snapshot and a series of per-chunk snapshots have different observable access/fault boundaries. Each later chunk must still name the original admitted binding and have current read authority; do not expand pre-reading beyond the selected API's qualified behavior. Preserve chunk ordering and actual native progress. |
| Transfer-count output | Admit its original binding separately from the data operand, with the correct width, extent and current write authority. Select the API-specific ordering of count initialization, data transfer, final count and error/fault publication; a valid data binding cannot substitute for a valid count binding. |
| Status and metadata outputs | Treat every independently addressed output as its own binding/access obligation, including size, position or structured result fields. Decode guest ABI layout explicitly. State which fields are defined for each success, short result and error case; result publication need not be an atomic multi-output transaction. |
| Overlapping guest outputs | Establish the selected API's order for overlapping data/count/status/metadata fields, or deliberately reject the overlap before native effects. Also qualify any permitted input/output aliasing and its snapshot order. Independently valid ranges do not resolve alias semantics. |
| Direct native access | MEM authority must cover the actual duration, extent, direction, relevant content interactions and final native use. Retained backing or a pointer obtained during an expired checked scope is insufficient, including for synchronous blocking calls. Retire that authority before a mutation-capable callback or wait that requires its release. |
| Stack-backed operands | Preserve invocation/stack incarnation, lifetime, byte-origin, protected-return-slot and current access rules. Completion inside a live synchronous invocation still obeys those checks. An expired stack or invocation is never revived by process/resource retention or by address reuse; no new pending-worker stack access is admitted here. |

The operation retains its actual native outcome independently of guest
publication. If a read consumes bytes or advances a cursor and copyback fails,
preserve that committed effect and progress. If a write commits a prefix and
count publication fails, preserve the prefix. Rejecting or suppressing any output
does not authorize replay, undo already committed effects or fabricate a
successful guest result. Preserve the selected API's error/count rules and
existing tagged memory/lifecycle failures. Current public EXITED/FAULTED cleanup
guarantees and callback-free native cleanup remain unchanged.
[RTP effect and terminal boundaries](../runtime-provider-architecture.md#terminal-outcomes-and-provider-loops)

The logical IO-M07–IO-M09 and IO-M18 controls distinguish original-binding
publication, address-only replacement, retained storage without current write
authority and independently replaced scalar outputs. They challenge those
relationships in live model objects; they do not qualify production MEM
capabilities, whole-call host exclusion or synchronous Win32 APIs.

## 6. Windows-to-Darwin execution assessment

The [Darwin supplement](guest-io-qualification/darwin-mechanisms.md) assesses all
seven candidate mechanisms, with pinned Apple source and documentation. The
following comparison identifies where mediation remains necessary.

| Windows requirement | Possible native mechanism | Additional Forge responsibility |
| --- | --- | --- |
| Synchronous file transfer | Direct blocking POSIX call | Scoped resource/buffer lifetime, native error capture, file position/partial effects, blocking transition |
| Guest nonblocking socket/pipe call | Native nonblocking descriptor | Guest error/short-transfer policy and preservation of shared descriptor flags |
| Retained stream transfer | Nonblocking retries plus kqueue/dispatch readiness | Stable operation/registration identity, actual transfer, fairness, cancellation of future retries and guest completion |
| Retained regular-file request | POSIX AIO, Dispatch I/O, or bounded worker | Qualify descriptor eligibility, cancel/drain behavior, buffering/offset/partial results and native-context lifetime |
| IOCP completion | Any qualified host execution strategy | Windows result/packet policy, key/operation payload, suppression, ordering, queue state and worker admission |
| APC completion | Any qualified host execution strategy | Guest thread routing, alertable-wait delivery, callback ABI/evidence, EXEC admission and retirement disposition |
| Event wait/signal | Specific native synchronization primitive | Guest manual/auto-reset state, atomic wait admission, timeout races, target identity and resumption checks |

`kqueue` readiness is neither a completed transfer nor a reservation of bytes.
IO-H02 deliberately drains a ready pipe before a later read; that read must
observe would-block. Dispatch-source cancellation does not interrupt its active
handler; IO-H04 keeps a handler behind a gate and observes cleanup only after
it is released. These are representative host mechanisms, not Windows semantics.

Pinned XNU source limits the examined POSIX AIO path to vnode-backed descriptors
and distinguishes queued cancellation from active work that cannot be cancelled
there; close can wait for outstanding work. Dispatch I/O has repeated handler
invocations and a final `done` indication, with best-effort stop. Neither fact
selects a universal backend. The archived Apple kqueue manual's unsupported-AIO
statement conflicts with the pinned XNU filter table; a native AIO consumer must
qualify the target SDK/kernel instead of treating that archive as current proof.
[Source conflict and limits](guest-io-qualification/darwin-mechanisms.md#source-qualification-and-conflicts)

Blocking occupies a host thread; readiness needs registration/retry bookkeeping;
dispatch introduces queue/data-object ownership; AIO introduces request/buffer
retention and limits; workers need both queue and byte budgets. These are cost
sources, not measured performance rankings. The fixtures make no throughput,
latency, scalability or zero-overhead claim.

## 7. Synchronization, blocking and process retirement

### 7.1 Required relationships

These are requirements for a future consumer, not a claim that current locks
already implement async admission. General concurrent guest execution remains
subject to [CONC](concurrent-guest-execution-research.md#6-minimal-blocking-and-wait-model).

| Competing actions | Required ordered decision | Work outside the short critical section |
| --- | --- | --- |
| Lookup / close / integer reuse | Validate entry incarnation, required access and resource state; acquire operation retention and admission before lookup escapes exclusion | Native submission, close effects, allocation and waits |
| Submission / immediate callback | Install the owned completion context and terminal claim before native submission; reconcile the submit return with any callback | Native transfer and terminal processing |
| Cancel / native completion | Match stable operation identity; serialize cancellation request state separately from the one-shot terminal claim | Host cancel request may race the terminal acknowledgement |
| Revocation / result publication | MEM authorizes the actual store to the original binding while revocation is excluded by its protocol | Waiting for native work; no long-lived general mapping lock |
| Guest callback / process or thread cutoff | EXEC admits the callback under the same terminal ordering as ordinary guest entry | Guest code, with internal resource/queue locks released |
| Process retirement / operation admission | Close new admission; classify already admitted operations and their independent retained obligations | Requests to cancel, native drain and final destruction |
| Queue insertion / event signal / waiter registration | Guest policy and CONC define publication visibility, signal consumption and lost-wakeup exclusion | Wakeup scheduling and guest continuation |

A plausible concrete admission sequence is to prepare fallible private storage,
enter the existing ordered process/resource admission protocol, bind resource
identity and MEM-issued buffer/metadata tickets, publish the owned native
context, then leave registry locks before submission. If any admission step
fails, release every acquired reservation once; no native work may retain an
unowned pointer. This is a composition obligation, not a new globally mandated
lock order. The first consumer must specify the actual locks and prove its
rollback paths against MEM/EXEC/CONC, including an inline completion callback.

Synchronization must publish data as well as counts. A future worker writes a
terminal record before publishing its ready state with the required ordering;
the consumer observes that state before reading the record. Choosing C++
release/acquire, mutexes or another mechanism does not by itself establish the
guest x86 memory model, event ordering or compiler access representation. CPU
and CONC own that qualification. The independent lifecycle model serializes
abstract transitions and cannot detect a real weak-memory or data-race defect.

### 7.2 Blocking and wait admission

The initial synchronous file path can remain on its current native carrier.
It releases broad registry locks before a potentially unbounded native call and
keeps only operands whose lifetime and access authority cover that call. Staged
native bytes can outlive a short guest-memory copy scope. A direct guest-backed
native operand instead needs MEM's explicit grant for the entire actual use;
ending a checked scope and retaining its raw pointer is never sufficient. This
does not prescribe a copy for every synchronous call.
After the call, it captures native error and progress before cleanup changes
them, and publishes only under the [original-binding contract](#54-minimum-synchronous-deferred-memory-contract)
before returning through the existing invocation. A successful fresh check of
the numeric output address does not establish that binding. Current managed
single-run admission may prevent concurrent teardown; the selected service and
embedding profile must establish the actual whole-call exclusion if it relies
on that approach. A RUNNING pin alone is insufficient. No new public execution
state or future blocking-state protocol is introduced here.

A retained guest wait needs CONC's atomic observe-or-register decision and
EXEC's continuation ownership. Signal, timeout, cancellation and retirement
compete to settle that wait once. Waking a native thread is insufficient to
resume a retired guest. A timeout does not cancel an unrelated I/O operation,
and an auto-reset signal is not an operation-completion counter. Host condition
variables/semaphores can implement pieces after their wakeup and ordering
contracts are qualified; they do not define Windows wait semantics.

### 7.3 Retirement without a circular wait

Proposed process retirement proceeds through separately owned obligations:

1. Close process submission and guest execution/publication admission at the
   established terminal boundary. Detach or mark guest entry routes under their
   existing owners; already admitted native operations keep their original
   resource identity.
2. Request API/resource-specific cancellation where available. A request that
   fails, finds nothing or cannot cancel active work does not release ownership.
3. Suppress or settle obsolete guest notification obligations under their
   platform rules. Do not run a completion routine merely to make cleanup happen.
4. Drain native users or transfer them to an explicitly owned isolated native
   retirement context. Buffers, descriptors, callback code/context and quotas
   remain charged until their actual last use.
5. Retire native owners after quiescence, and publish the external lifecycle
   result according to the accepted embedding contract.

Step 4 is an **architectural choice requiring review**, not permission to alter
current public `EXITED`/`FAULTED` behavior. At the audited baseline, managed
stream finishing and native resource retirement precede that public result.
Returning a public terminal result while a host operation remains outstanding
would require explicit EXEC/RTP/embedding guarantees about host storage,
artifact unloading, destruction, diagnostics and deferred cleanup. Until that
contract is accepted, either drain within the existing contract or reject a
resource/execution profile that cannot meet it. A retained process pointer alone
does not solve embedding lifetime.

An operation must not require a fresh lookup through the guest handle being
retired to finish. Resource retirement must not hold a lock while waiting for an
operation that needs that lock to settle. Native cleanup must not wait for a
guest callback that cutoff has forbidden. Queue shutdown must not require a
cleanup job on the same exhausted worker pool it is synchronously joining.
These rules break the resource → operation → guest delivery → resource cycle.

Retaining a native descriptor duplicate can also delay EOF or native last-close
effects. It is an ownership mechanism, not an implementation of Windows semantic
closure. The resource family must perform its required close/cancel/shutdown
effects at the guest-defined boundary while preserving every native borrow until
quiescence. The pipe closure result in IO-O06 and deferred duplicate use in
IO-H03 establish different, explicitly scoped facts. A backend that cannot
separate safe native retention from required guest closure effects is unsuitable
for that profile until additional mediation is qualified; neither an extra
reference count nor closing a reusable integer from another thread resolves it.

Slow or uninterruptible native work remains a progress risk even when ownership
is safe. Bounded workers alone do not bound queued memory or guarantee progress.
The consumer must reserve cleanup capacity, bound queued/live bytes and pending
records, account for post-cancel retention, and choose explicit close/BUSY/drain
behavior. A watchdog can diagnose a stall; it cannot authorize freeing memory
still reachable by native code. This task supplies no prompt-cancellation or
finite worst-case drain guarantee for all Darwin resources.

## 8. Multi-guest boundaries and specialization

Windows x64 on macOS ARM64 is the sole implementation target. The following
hypotheticals challenge where policy belongs; they authorize no guest plugin or
new public ABI. [Upstream inventory](guest-io-qualification/upstream-sources.md)

### 8.1 Component classification

| Component or responsibility | Classification | Composition boundary |
| --- | --- | --- |
| Stable incarnation, move-only ownership, terminal claim, quota and derived routing helpers | Reusable Forge mechanism | Small concrete helpers where an actual consumer needs them; no mandatory universal operation base class |
| Windows pending/error rules, cancellation selectors, event/IOCP/APC policy | Guest-platform semantic policy | Windows family adapters choose admission, publication and notification semantics |
| `OVERLAPPED` widths/offsets, guest pointer and callback marshalling | Guest ABI adaptation | Decode guest values explicitly; never cast guest storage to native ABI structures |
| File position, pipe message boundaries, socket shutdown, event reset rules | Resource-family-specific behavior | Concrete family state and policy; shared retention does not unify effects |
| POSIX transfer, readiness registration, dispatch request, AIO or worker execution | Host execution mechanism | Host-owned request/buffer/descriptor boundary reports native outcomes |
| FILE/fd buffering, errno, flush and provider shutdown | Runtime-provider integration | One coherent provider occurrence uses platform resource mediation |
| Allocation/view/backing identity, access, revocation, copies and retained backing contract | Existing MEM responsibility | Operation consumes MEM-issued capabilities; no shadow range registry |
| Invocation/continuation/callback admission and terminal boundary | Existing EXEC responsibility | Retention cannot grant execution; no entry from an arbitrary native callback |
| Inter-thread ordering, wait registration, lock/progress protocol and execution leases | Existing CONC responsibility | No general guest concurrency admitted by I/O fixtures |
| Guest memory event lowering and x86/ARM ordering requirements | Existing CPU/MEM/CONC responsibility | Native completion publication must participate in the chosen memory model |

### 8.2 Hypothetical Linux x86-64

Linux readiness APIs describe readiness interests and repeated opportunities to
attempt a transfer. They do not become Windows overlapped requests by renaming
the result. A persistent interest may generate many reports and can outlive any
individual `read`/`write`; an `EAGAIN` retry is not a completed pending request.
The reusable parts are registration identity, owned endpoint storage, bounded
queues and stale-event rejection. Readiness flags, edge/level rearming, close
rules, syscall result conventions and signal interruption remain Linux policy.

POSIX AIO separates submission, completion/error observation, one-time result
retrieval and optional notification; its `aiocb` layout and signal semantics are
guest ABI/policy, while an owned native request is a host mechanism. Darwin AIO
need not implement every Linux descriptor, offset, cancellation or notification
case. This is a portability boundary, not qualification of Linux AIO on Forge.

The pinned liburing documentation gives a sharper challenge: multishot receive
can produce repeated completion entries; `IORING_CQE_F_MORE` says whether more
can follow. A completion without that flag ends the request's multishot lifetime.
`IOSQE_CQE_SKIP_SUCCESS` permits successful requests without a success CQE.
Therefore exactly-once **ownership settlement** cannot mean exactly one guest
notification, and a received progress entry cannot automatically retire the
subscription. Buffer selection, per-shot ownership and final cancellation would
need distinct policy. Guest `user_data` is a payload, not necessarily a unique
internal identity. The two pinned upstream manpages establish these stress
cases; no io_uring emulation or Linux-native test is included. [L01/L02](guest-io-qualification/upstream-sources.md#linux-stress-case-sources)

### 8.3 Hypothetical Windows x86-32

The same admitted resource/operation identities need not shrink to 32 bits.
Guest handles, pointers, `OVERLAPPED` fields, completion keys and callback
arguments do follow the selected guest ABI. A 32-bit guest `OVERLAPPED` is not
layout-compatible with the native 64-bit request and must be decoded into owned
native metadata, with checked narrowing for guest outputs. Offset fields and
unions, pointer-sized status fields, reserved initialization and sentinel/low-bit
rules remain explicit. Callback calling convention, stack cleanup, register
preservation and exception/terminal return would need separate compiler/EXEC
qualification. Retaining the native callback context establishes none of those
ABI facts. This task does not infer full x86-32 behavior from Windows x64 runs.

### 8.4 Costs and opportunities

Static service binding can select a concrete Windows file adapter and Darwin
strategy at build time. A direct synchronous call can use stack-owned outcome
and resource borrows with no queue or per-call dynamic allocation. Future
retained operations may use an owned concrete record, with an erased callback
only at the native boundary that requires it. Factor identity/settlement helpers
after demonstrated reuse rather than add a speculative cross-guest interface.

Potential costs are lookup indirection, operation allocation, atomic reference
counts, locks, generation checks, queue nodes, retained descriptors, staging
copies, cache traffic and extra carrier hops. Sharing one owner can avoid an
extra close obligation but may introduce contention; staging can simplify
revocation while consuming bandwidth; keeping metadata after buffer release can
reduce retention while adding a second record. No ranking, zero-cost claim or
universal optimization is justified by these functional fixtures. Measure a
named real consumer after the safety and semantic gates pass.

## 9. Proposed invariant ledger and IO.1a reconciliation

Every IO-EI invariant is **proposed**. The evidence column names a challenge or
existing authority, not proof of production implementation.

| ID | Required invariant | Evidence / remaining obligation |
| --- | --- | --- |
| IO-EI01 | An admitted operation and resource remain bound to stable identities independent of reusable guest/native integers | IO-M handle/resource/operation reuse scenarios; IO-H05; production lookup/close gate |
| IO-EI02 | Every owned submission and terminal obligation settles once, including immediate completion, rejection, duplicate and delayed events | IO-M model terminal counts and negative controls; native inline-callback consumer still required |
| IO-EI03 | Backing retention never substitutes for MEM access authority over the actual access | MEM contracts; IO-M revocation/publication rejection |
| IO-EI04 | Completion cannot write through a superseded allocation/view or admitted operation binding into an unrelated incarnation | IO-M address/metadata reuse; unannounced in-place misuse limitation in §5 |
| IO-EI05 | No callback or continuation enters after EXEC's terminal admission cutoff | EXEC/CONC; IO-M enumerated cutoff schedules; no native APC qualification |
| IO-EI06 | Native descriptor, buffer, metadata and callback context survive every native borrower and final callback return | Native ownership fixtures and IO-M deferred cleanup; family-specific final-use gate |
| IO-EI07 | Cancellation, publication rejection and retirement preserve committed external effects and valid partial progress | IO-H06; IO-M partial-effect scenario; Windows partial-warning gate remains |
| IO-EI08 | A cancellation request or acknowledgement is not native terminal completion or reclamation eligibility | IO-O04/05 and IO-H04; IO-M before/after-terminal cases |
| IO-EI09 | Notification cardinality, ordering, suppression and target are supplied by guest/API policy | IO-O08, documented APC/IOCP distinctions and Linux stress cases |
| IO-EI10 | Every pending native/publication/notification obligation has a named owner and accounted finite reservation | Model ownership counts; consumer exhaustion/backpressure qualification outstanding |
| IO-EI11 | Resource retirement and operation completion cannot require each other's held locks or a closed admission route | §7 protocol and CONC; model is not a deadlock/progress proof |
| IO-EI12 | Mandatory native safety cleanup completes without executing guest code | RTP/EXEC; IO-M process cutoff and deferred cleanup |
| IO-EI13 | Admission binds authority before lookup exclusion ends and before native submission can complete | IO.1a IO-I14/15; implementation-specific admission/callback gate |
| IO-EI14 | Errors preserve their native/API/runtime domains and capture timing; a host ownership failure is not fabricated guest success | Current source audit; exact native error/result predicates |
| IO-EI15 | Transfer of notification ownership can release heavy operation storage only after every native and publication borrower is settled | Proposed ownership matrix; carrier-specific consumer gate |
| IO-EI16 | A blocking native call, guest callback or completion wait holds no broad resource/process registry lock | Current synchronous source boundary and CONC; first consumer lock/progress review |

The [IO.1a invariants](guest-resource-architecture.md#13-minimum-invariants-for-review)
remain unchanged. This table makes every IO-I relationship explicit.

| Existing invariant | IO.1b reconciliation |
| --- | --- |
| IO-I01 | Operation tokens and native completion context are internal; neither exposes native pointer/fd meaning as guest handles |
| IO-I02 | Entry, resource and operation are three distinct lifetimes; one resource can have many operations |
| IO-I03 | Entry removal and one-shot family cleanup remain separate from operation storage drain; no universal cancel-on-close rule |
| IO-I04 | The admitted operation retains the authoritative native owner or an explicit transferred/duplicated obligation |
| IO-I05 | A delayed event or cancel request uses original operation/resource incarnation, never an integer re-lookup |
| IO-I06 | Retained operation authority does not authorize a new handle publication, duplication or arbitrary resource action |
| IO-I07 | Retaining resources, buffers or contexts grants neither guest access nor guest execution |
| IO-I08 | Pending acquisition settlement remains once-only; operation admission has its own once-only settlement and cannot undo acquisition effects |
| IO-I09 | Native operation cleanup never depends on an APC, guest destructor or resumed originating thread |
| IO-I10 | Operation routing indexes derive from owned records; MEM, EXEC, resource and provider state keep one authority each |
| IO-I11 | Duplicates retain native close ownership without pretending shared flags/offsets are private; embedding host ownership is preserved |
| IO-I12 | Internal identities are independent of guest pointer width; x86-32 adaptation remains explicit |
| IO-I13 | File, socket, pipe, wait and notification families keep their own close/cancel/error semantics |
| IO-I14 | Lookup binds original identity plus the needed operation grant before leaving mutation exclusion |
| IO-I15 | New guest-reference publication still obeys acquisition/semantic-retirement ordering; operation-result publication additionally needs its own live target/binding and MEM/EXEC admission |

IO-I15 does **not** imply that closing one initiating handle always suppresses
results of an already admitted operation. Its grant and resource-family rules
can permit completion after handle removal. Conversely, keeping a resource alive
does not reopen process publication or a retired guest memory binding. A future
implementation must compose those orderings without changing IO.1a's authority.

## 10. Proposed decisions and alternatives

| ID | Proposed direction | Reason / acceptance dependency |
| --- | --- | --- |
| IO-ED01 | Stable independently owned state only for work or obligations that outlive the call | Prevent integer/address/thread reuse hazards without imposing heap identity on synchronous calls |
| IO-ED02 | Separate execution, cancellation, publication, notification and retirement dimensions | Native/reference contracts do not supply one linear completion event |
| IO-ED03 | Keep a minimal synchronous file/socket route independent of retained async infrastructure | FS.1/NET.1 can qualify useful direct operations and errors first |
| IO-ED04 | Select memory strategy per operation through MEM; initially use scoped checked access or explicit staging where justified | No external retention capability is assumed; MEM review required before retained/direct policies |
| IO-ED05 | Permit distinct concrete Darwin strategies behind resource-family boundaries | Readiness, file AIO, dispatch and blocking calls have different terminal contracts |
| IO-ED06 | Bind native completion context before submission and settle terminal ownership once | Handles immediate completion and delayed/duplicate events without double release |
| IO-ED07 | Make Windows notification and cancellation selectors explicit platform policy | No generic exactly-one-notification, cancel-implies-free or close-implies-cancel rule |
| IO-ED08 | Bound records, retained bytes, queues and post-cancel retirement, with owned cleanup progress | Bounded workers alone do not bound retention or guarantee drain |
| IO-ED09 | Preserve current public terminal cleanup guarantees pending a reviewed deferred-retirement contract | EXEC/RTP/embedding must approve any native state surviving public terminal return |
| IO-ED10 | Admit guest completion code exclusively through EXEC; use CONC for wait/ordering protocols | Native threads and retained contexts do not grant guest execution |
| IO-ED11 | Keep native fixtures, independent models and Forge regression evidence distinct | Native APIs and model success do not qualify a production async subsystem |
| IO-ED12 | Compose concrete consumers first; extract only demonstrated common identity/ownership helpers | Avoid speculative cross-guest interfaces and unmeasured indirection |

| Alternative rejected as a universal default | Reason; narrower use still possible |
| --- | --- |
| Handle/fd/VA/`OVERLAPPED*` as operation identity | Reuse and multiple outstanding operations break identity; guest selectors still participate in policy |
| Cancel or close immediately releases buffers | Native code may still access them; some operations cannot promptly stop |
| One completion bit and exactly one callback | IOCP suppression, event state, APC routing, dispatch chunks and multishot completion need independent obligations |
| Pin every guest mapping | Violates or delays MEM revocation/reuse unless explicitly contracted; can retain unbounded memory |
| Stage every request | Avoids some native lifetime risks but adds copies, snapshot semantics, copyback failure and memory pressure |
| Zero-copy every request | Requires backing retention plus actual access authority/alignment/concurrency, not only a stable pointer |
| Revalidate the current guest VA only at completion | Can successfully write into an unrelated reused allocation; original binding must also match |
| One global event loop or worker pool | No demonstrated universal fit; queue/worker starvation and family-specific cancellation remain |
| Hold the process/resource lock through native work | Creates blocking, retirement and callback deadlocks; short admission with retained ownership is required |
| Cleanup by running the guest completion callback | Terminal cutoff or an unalertable/exited thread can prevent delivery forever |
| Treat a Linux model as Windows/Darwin qualification | The model tests proposed invariants without executing those APIs or kernels |

These rejected defaults are not product API bans. A particular file backend may
use a worker or staging, and a reviewed MEM contract may grant a native pin. Its
consumer must establish semantics, budgets and final-use conditions explicitly.

## 11. Risk register and unresolved verification

### 11.1 Risks

| ID / priority | Risk and consequence | Mitigation / closure owner |
| --- | --- | --- |
| IO-EK01 / critical | Native borrower outlives buffer, request context, descriptor or executable callback code | Owned completion context, final-use acknowledgement and teardown tests; MEM/EXEC/host consumer |
| IO-EK02 / critical | Reused handle/fd/VA/operation address retargets a delayed event or store | Incarnation-bound admission and original publication binding; IO.2a/MEM |
| IO-EK03 / critical | Retained context bypasses terminal cutoff and executes guest code | EXEC admission at delivery; explicit obsolete-notification disposition |
| IO-EK04 / high | Cancellation success is mistaken for terminal completion | Separate request and terminal claims; native cancel/race profiles per family |
| IO-EK05 / high | Native effects are repeated or discarded after publication failure | Record committed progress independently; no automatic retry after terminal effects |
| IO-EK06 / high | Close/drain waits under a lock needed by completion, or cleanup requires a stopped carrier | Lock/order and progress review, owned native cleanup path; CONC/RTP |
| IO-EK07 / high | Uncancelable operations or undelivered notifications retain unbounded state | Admission quotas, smaller delivery records, explicit drain/BUSY/retirement policy |
| IO-EK08 / high | IOCP/event/APC result timing or suppression is flattened into one rule | Carrier-specific native probes and Windows policy; source ambiguity remains a gate |
| IO-EK09 / high | Direct/native accesses violate MEM revocation or the guest memory model | MEM-issued authority and CPU/CONC representation; no extension from storage pin alone |
| IO-EK10 / medium | Readiness, dispatch chunks or native AIO completion are misclassified | Concrete host strategy contracts and per-adapter terminal validation |
| IO-EK11 / medium | Provider flush/descriptor close duplicates platform ownership or loses partial effects | RTP coherent domain, explicit transfer and independent native cleanup |
| IO-EK12 / medium | Evidence hashes pass while semantics or platform scope are wrong | Coordinated corruption controls, exact producer/platform records and applicability checks |

### 11.2 Verification and architectural review gates

All rows below remain open unless a later consumer supplies separately retained
evidence. The bounded profiles in this PR do not close them by analogy.

| Gate | Missing decision or observation | Track / smallest useful follow-up |
| --- | --- | --- |
| IO-EV01 | Minimal file read/write/seek/close behavior, access/EOF/error/offset and fault ordering | FS.1: bounded native file profile plus Forge implementation differential tests |
| IO-EV02 | MEM external backing retention/access grant, revoke/remap/stack lifetime and async publication interface | MEM + IO.2a: agree capability contract and failure outcomes before any retained direct buffer |
| IO-EV03 | IOCP status fields before/after dequeue, immediate-error/warning behavior and implicit-file-event suppression | Windows I/O consumer: targeted native x64 traces; do not extrapolate event-only results |
| IO-EV04 | APC/Ex alertable delivery, callback ABI, thread exit and reentrancy | EXEC + Windows I/O: native reference plus admitted guest callback prototype |
| IO-EV05 | `CancelIo` thread scope, `CancelSynchronousIo`, cross-thread cancel and driver-specific failure | Windows I/O + NET.1: controlled native profiles retaining buffers until terminal |
| IO-EV06 | Socket connect/accept/read/write/shutdown/close, duplicate selection state and pending writes | NET.1: Winsock vs Darwin socket profile; neither pipe fixture substitutes |
| IO-EV07 | POSIX AIO/Dispatch I/O actual submit, repeated callbacks, stop/cancel/drain and limits | Host consumer: target macOS ARM64 fixtures for the selected mechanism |
| IO-EV08 | Wait registration, timeout/signal/retirement races and shared event state under real concurrency | CONC + EXEC: bounded event protocol before general dispatcher work |
| IO-EV09 | Public terminal return with isolated native state, host unload/destruction and diagnostics | EXEC/RTP/embedding + IO.2a architectural acceptance; current cleanup contract remains |
| IO-EV10 | Real synchronization, weak-memory ordering and compiler representation across completion threads | CONC + CPU + MEM: actual concurrent implementation litmus and race tooling |
| IO-EV11 | Exhaustion, saturation, uncancelable work and finite retention/progress policy | First retained-operation consumer: bounded byte/queue budget and stalled-backend tests |
| IO-EV12 | Guest invalid lifetime disposition, in-place `OVERLAPPED` reuse and partial-result publication failures | Windows policy + MEM: defined safety outcomes without promising undefined guest behavior |
| IO-EV13 | Performance and allocation/refcount/copy/queue overhead | Actual FS/NET consumer: reproducible workload and cost breakdown after correctness |
| IO-EV14 | Additional guest platform/ABI semantics | No current implementation dependency; reconsider only with an authorized Linux or x86-32 consumer |

Unspecified or undefined Windows races are recorded as limits, especially closing
the exact handle while a wait is pending and premature reuse of caller-owned
operation storage. They are not acceptance predicates requiring a fabricated
winner. Unsupported native experiments remain unsupported until run on their
required platform; a source reading is not promoted to runtime evidence.

## 12. Experimental qualification and limits

The canonical [qualification record](guest-io-qualification/README.md) retains
producer commits, exact host/SDK/compiler profiles, commands, raw values,
normalized observations, failed captures and final validation results. The
[source inventory](guest-io-qualification/upstream-sources.md) separates upstream
authority from specimen producer identity. Historical receipts are immutable;
later predicate fixes or captures do not rewrite a failed result as success.

The Windows specimen uses controlled local named pipes for IO-O01–IO-O09.
Actual `ERROR_IO_PENDING`, event/result queries and actual immediate return
qualify their paths. Race outcomes are accepted only when cancellation, terminal
status and transferred data agree; no winner frequency is required. IOCP absence
probes are bounded corroboration of documented behavior, not a proof about all
future time. The Darwin specimen uses six pipe/kqueue/dispatch scenarios, with
gates and joins rather than correctness sleeps. Descriptor-number replacement
is deliberate and defined; no test dereferences freed storage.

The independent model has 21 scenarios, including 20 bounded orderings of
cancellation, terminal outcome, publication, delivery and process cutoff. It
checks each schedule separately as well as totals. The versioned
`bounded-lifecycle-traces-v2` evidence retains each world's actual action and
ownership transitions; older `bounded-lifecycle-v1` receipts contain only the
previous outcome summaries and are validated at that narrower scope. Safe negative controls
demonstrate wrong-incarnation publication and retention-only admission using
live objects; they deliberately violate proposed invariants without undefined
memory access. Duplicate/delayed completion and deferred cleanup are model
events, not fabricated native observations. [Model predicates and scope](guest-io-qualification/lifecycle-model.md)

Validators check semantic values and relationships after binding historical
source identity. Their controls corrupt both raw and normalized observations and
recompute the digest, including a model control that swaps two schedule outcomes
while preserving aggregate totals. New controls also exchange actual traces,
move decisions across terminal/cutoff boundaries and challenge premature
destruction without changing outcome counters. The failed Windows discovery is
checked against every reached stage and its audited original predicate, without
being reclassified as success. Legitimate cancellation/descriptor/diagnostic
variations remain valid. Sanitizer results apply only to the named standalone
translation unit and exercised paths; no Forge, system-library, kernel, leak or
race qualification follows from ASan/UBSan fixture success.

## 13. Actionable downstream handoff

| Track | Can proceed now without a complete async subsystem | Gate before retained/concurrent work |
| --- | --- | --- |
| FS.1 / FS.1a | Minimum synchronous profile below; concrete resource owners and file semantics under IO.1a; FS.1a evidence hardening proceeds independently | Qualify whole-call stability or original-binding deferred access before the first synchronous consumer; qualify cancel/carrier policy separately when async support is proposed |
| NET.1 | Source/native research and bounded synchronous or nonblocking socket operations; actual syscall result is terminal for that call | Winsock-specific cancel/close/shutdown, readiness retry ownership, connect/accept, pending buffers and notifications; IO-EV06 |
| MEM | Continue established backing/view/revocation/scoped-access work independently | Explicit retained native buffer/access and incarnation-safe deferred publication contracts; IO-EV02/12 |
| EXEC | Preserve managed admission and terminal contracts; assess synchronous blocking transitions | Admitted callbacks/continuations, alertable waits and public-terminal/deferred cleanup decision; IO-EV04/09 |
| CONC | Continue memory model, lease and bounded event/wait research independently | Lookup/admission/close ordering, terminal claims, lost wakeups, lock order, starvation and cleanup progress; IO-EV08/10/11 |
| RTP | Continue coherent provider buffering/descriptor/state-domain integration | Distinguish buffer acceptance/native transfer/guest cleanup/native cleanup and occurrence retirement with pending work |
| CPU | Continue ISA/ABI and memory-event research independently | Completion thread publication participates in CPU/MEM/CONC ordering; callback ABI is not established by native callback execution |
| IO.2a | Reconcile IO-D01–IO-D16, IO-ED01–IO-ED12 and IO-EI01–IO-EI16 with authority owners, including the synchronous FS.1 handoff | Resolve first-consumer access/publication and terminal-cleanup policies before IO.2b implementation planning; select common retained-operation machinery only for a concrete consumer |

### Minimum synchronous filesystem contract

1. Resolve the guest handle in its process/family, validate access and bind the
   resource/entry identity before releasing lookup exclusion. Preserve existing
   shared offset/flags and close ownership; no late native integer lookup.
2. Decode Windows x64 arguments and checked sizes through the service catalogue.
   Before effects, establish [approach A or B](#54-minimum-synchronous-deferred-memory-contract)
   for each deferred data, count, status and metadata access. Select the source
   snapshot/chunk policy, content-mutation restrictions, output/fault ordering
   and overlap handling explicitly. Numeric-address preflight alone is
   insufficient; original-binding obligations last until the operand's actual
   final access.
3. Perform the native operation without broad registry locks. Define blocking
   preconditions under the admitted managed and embedding contract. Owned
   staging survives native use; any direct native access has MEM authority
   covering its actual duration and extent. Capture native error immediately
   and account for EOF, short transfers, interruption and every committed prefix.
4. Publish only to the original admitted bindings with current applicable MEM
   authority. Preserve API-specific data/count/metadata order and EXEC terminal
   admission. Publication rejection preserves native effects and exact progress;
   it never authorizes replay or retargeting. Return guest result/last-error
   policy separately from a runtime memory/lifecycle failure.
5. Release every local/native owner on all paths independently of guest callbacks.
   Close retains its resource-family effects. Preserve native cleanup before
   current public EXITED/FAULTED publication; process/resource retention grants
   no extra memory or execution authority.
6. Qualify bounded file operations, access denial, EOF, invalid buffer/handle,
   original-binding and permission changes, scalar/alias faults, chunked input,
   partial effects and terminal cleanup against the selected contract and the
   translated Forge path. Existing pipe observations and logical model controls
   supply constraints, not production file API or MEM conformance.

This minimum does not require an operation registry, a new heap allocation for
every syscall, IOCP/APC support, a worker pool, a dispatcher or concurrent guest
threads. Decisions that actually cross an existing MEM/EXEC/RTP boundary must be
reviewed by that authority; independent research need not pause for them.

### FS.1 synchronous handoff reconciliation

IO.1b.1 inspected FS.1 from PR #66 at
[`58ed2223a9fac13e6e3b677a4fc815e193cdd4c7`](https://github.com/RecastIR/forge/commit/58ed2223a9fac13e6e3b677a4fc815e193cdd4c7),
particularly [§6–6.2](https://github.com/RecastIR/forge/blob/58ed2223a9fac13e6e3b677a4fc815e193cdd4c7/docs/research/guest-filesystem-architecture.md#6-minimal-synchronous-operation-contract)
and [§12–17](https://github.com/RecastIR/forge/blob/58ed2223a9fac13e6e3b677a4fc815e193cdd4c7/docs/research/guest-filesystem-architecture.md#12-explicit-handoffs).
FS.1/FS.1a subsequently merged at main `ba7b67f806896349065ead040185287b59294144`.
Reinspection of PR #66 head `71fa3ac0694c0d2ecc54efdaeffe43dc25eb42d6`
confirmed that the synchronous contract is unchanged from the proposal above.
This is a separately versioned proposal, not an update to IO.1b's production
source audit. IO.1b.1 does not edit FS.1's in-progress artifacts.

The proposals share original-binding deferred access; separation of retained
storage from current permission; data and scalar-output obligations; committed
effect/cursor preservation; release of broad registry locks before blocking;
and callback-free native cleanup before the existing public terminal result.
FS.1 explicitly identifies the same whole-call stability or identity-bound
access prerequisite. Clarifying IO.1b's minimum contract resolves its previous
ambiguity; no different memory authority is needed.

| Remaining policy choice | FS.1 first-slice proposal and IO.1b relationship | IO.2a decision |
| --- | --- | --- |
| Source content and chunking | FS.1 excludes concurrent mutation of admitted input and bindings, including by the embedder. IO.1b permits a broader snapshot policy only when separately specified and qualified; same-allocation retention is not content exclusion. | Accept and verify FS.1's conservative whole-call restriction for the first slice, or identify the MEM/CONC access and content policy required to admit a broader one. |
| Staging versus direct access | FS.1 selects bounded owned staging and no guest pointer across blocking native work. IO.1b allows other concrete strategies only with MEM's actual-use grant. | Retain staging for the first file consumer unless a separately reviewed direct-access profile establishes authority, mutation and last-use conditions. |
| Data, count, metadata and aliases | FS.1 preflights ranges and preserves late effects, but leaves overlapping outputs to a defined order or pre-effect rejection. IO.1b's paired-publication model is not a Windows multi-output transaction guarantee. | Choose exact per-API initialization, copyback, count/status, error and tagged-fault order; define or reject each admitted overlap before effects. |
| Blocking and cursor ownership | FS.1 permits per-open serialization across the call and proposes one explicit cursor with positioned I/O. IO.1b forbids broad table/domain/process/MEM locks over blocking work. | Set lock/progress order and one cursor authority, including chunked operations and imports; no callback may be needed while a blocking per-open lock is held. |
| Retirement and failure | Both preserve actual native progress and current public cleanup guarantees. Isolated native state after public terminal return is a separate future proposal. | Keep the existing terminal boundary for the first slice; specify late-publication failure and precise resource-close ownership without replay. |

The following are **first-consumer gates**, not claims discharged by the
independent lifecycle model:

| Required qualification | Existing obligation carried forward |
| --- | --- |
| Verify the chosen whole-call stability contract across all admitted service/re-entry and embedding mutation paths, or demonstrate MEM-bound access rejecting replacement allocation/view/backing and revoked authority at every deferred access. | IO-EV01/02/12; FS.1 original-binding integration gate |
| Exercise read copyback, each write chunk and independently addressed count/status/metadata outputs; preserve untouched replacement storage and native progress when publication fails. | IO-EI03/04/07; IO-EV01/12 |
| Qualify stack lifetime/safety checks, allowed snapshot timing, input/output aliasing and API-specific partial-error/fault ordering; reject unsupported overlap before effects. | IO-EV01/02/12; MEM scoped access and stack contracts |
| Demonstrate the selected per-open/cursor protocol with real owners and blocking boundaries, and preserve callback-free cleanup before public EXITED/FAULTED. | IO-EI06/11/12/16; IO-EV01/09/10 and FS.1 lifecycle gates |
| Retain the applicable native Windows reference and translated Forge tests for each admitted API/subcase. Logical serial traces cannot qualify production synchronization or API behavior. | IO-ED11; IO-EV01/10 |

IO.2a remains architectural reconciliation. IO.2b follows with an independently
verifiable implementation sequence after those choices are accepted. NET.1 and
FS.1a can proceed independently; this clarification neither admits production
filesystem support nor makes asynchronous infrastructure a prerequisite.

## 14. Memory and resource safety assessment

Current source safety depends on scoped invocation/checked-copy lifetimes,
managed RUNNING retention and concrete descriptor owners. That retention alone
does not establish whole-call memory-binding or content stability. The first
synchronous consumer must qualify the explicit §5.4 contract. The proposed
pending model replaces none of those authorities. It requires explicit owned native
state across return, independently checked guest access/publication, incarnation
matching and terminal execution admission. Each fixture records actual owner
release or joins/callback quiescence; model destructors and settlement counts
challenge once-only retirement. Native cleanup remains independent of guest
callback delivery.

The final change is research and isolated qualification only. No production
async engine, event loop, worker pool, Windows API, filesystem/socket subsystem,
universal operation interface, general concurrent execution, additional guest
platform or public ABI change is implemented. The focused PR remains unmerged
for architectural review. Native evidence and repository gate status are
reported in the qualification record and PR, with outstanding obligations above
kept explicit.
